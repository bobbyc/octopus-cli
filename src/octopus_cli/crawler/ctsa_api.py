from __future__ import annotations

import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import quote

import pandas as pd
from bs4 import BeautifulSoup
import requests

from .session_api import SessionAPIHandler
from .ctsa_report_page import CTSAReportScorePage
from octopus_cli.tool.path_safety import safe_output_path, sanitize_filename
from octopus_cli.tool.schema import STANDARD_RESULT_COLUMNS, standardize_result_df
from octopus_cli.tool.url_safety import validate_url
from .ctsa import (
    ctsa_soup_parse_game_data_form,
    ctsa_soup_parse_meet_events_table,
    ctsa_soup_parse_meets,
    ctsa_soup_parse_best_record_form,
    ctsa_soup_parse_best_record_table,
    ctsa_soup_parse_team_inquiry_form,
    ctsa_soup_parse_team_inquiry_table,
)


__all__ = [
    "CTSA_CANONICAL_GAME_DATA_URL",
    "ctsa_game_data_url",
    "ctsa_practice_url",
    "ctsa_best_record_url",
    "ctsa_team_inquiry_url",
    "CTSAAPIHandler",
    "Meet",
    "ctsa_results_to_standard_schema",
    "ctsa_team_results_to_standard_schema",
    "CTSA_STANDARD_RESULT_COLUMNS",
    "download_meet_to_origin",
    "combine_from_origin",
]


# Default (no year suffix). Some years are hosted under /CTSA_<year>/.
CTSA_CANONICAL_GAME_DATA_URL = "https://ctsa.utk.com.tw/CTSA/public/race/game_data.aspx"
CTSA_PRACTICE_URL = "https://ctsa.utk.com.tw/CTSA/practice.aspx"
CTSA_BEST_RECORD_URL = "https://ctsa.utk.com.tw/CTSA/public/race/best_record.aspx"
CTSA_ALLOWED_HOSTS = ("ctsa.utk.com.tw",)
DEFAULT_TEAM_INQUIRY_MAX_PAGES = 100


def _validate_ctsa_url(url: str) -> str:
    return validate_url(url, allowed_hosts=CTSA_ALLOWED_HOSTS, allowed_schemes=("https",))


def _ctsa_base_prefix(year: Optional[str | int] = None) -> str:
    if year is None:
        return "https://ctsa.utk.com.tw/CTSA"

    year_str = str(year).strip()
    if not year_str:
        return "https://ctsa.utk.com.tw/CTSA"

    # Allow passing "CTSA_114".
    if year_str.upper().startswith("CTSA_"):
        year_str = year_str.split("_", 1)[1].strip()

    if not re.fullmatch(r"\d{1,3}", year_str):
        raise ValueError(f"Invalid CTSA year: {year!r}")

    return f"https://ctsa.utk.com.tw/CTSA_{year_str}"


def _extract_year_from_ctsa_url(url: str) -> Optional[str]:
    m = re.search(r"/CTSA_(\d{1,3})/", str(url))
    return m.group(1) if m else None


def ctsa_game_data_url(*, year: Optional[str | int] = None) -> str:
    """Return the CTSA game_data.aspx URL.

    - Default (year is None/empty): https://ctsa.utk.com.tw/CTSA/public/race/game_data.aspx
    - Year-specific (e.g. 114):     https://ctsa.utk.com.tw/CTSA_114/public/race/game_data.aspx
    """
    return f"{_ctsa_base_prefix(year)}/public/race/game_data.aspx"


def ctsa_practice_url(*, year: Optional[str | int] = None) -> str:
    """Return the CTSA practice.aspx URL (with optional ROC year prefix)."""
    return f"{_ctsa_base_prefix(year)}/practice.aspx"


def ctsa_best_record_url(*, year: Optional[str | int] = None) -> str:
    """Return the CTSA best_record.aspx URL (with optional ROC year prefix)."""
    return f"{_ctsa_base_prefix(year)}/public/race/best_record.aspx"


def ctsa_team_inquiry_url(*, activity_id: str, year: Optional[str | int] = None) -> str:
    """Return the CTSA default.aspx team inquiry URL (with optional ROC year prefix)."""
    encoded_id = quote(str(activity_id).strip(), safe="")
    return f"{_ctsa_base_prefix(year)}/public/race/default.aspx?Activity_ID={encoded_id}"


def _ctsa_default_headers(*, referer: Optional[str] = None) -> Dict[str, str]:
    headers: Dict[str, str] = {
        # CTSA frequently blocks the default python-requests UA.
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-TW,zh;q=0.9,en-US;q=0.8,en;q=0.7",
        "Connection": "keep-alive",
    }

    if referer:
        headers["Referer"] = referer
    return headers


CTSA_STANDARD_RESULT_COLUMNS: List[str] = list(STANDARD_RESULT_COLUMNS)


@dataclass(frozen=True)
class Meet:
    id: str
    name: str


class CTSAAPIHandler(SessionAPIHandler):
    """CTSA crawler entrypoint (fixture-first, KCSAT-style).

    This handler uses SessionAPIHandler for HTTP session management.

    Fixture resolution order for HTML:
    1) `fixture_dir/<fixture_name>` if provided
    2) `cache_dir/<fixture_name>` if provided (simple file cache)
    3) Live network via SessionAPIHandler

    Notes:
    - `game_data.aspx` is an ASP.NET form; selecting a meet is done via POST.
    - The returned HTML contains a year-specific base link (e.g. /CTSA_111/...) which
      the parsers use to construct absolute event/report URLs.
    """

    def __init__(
        self,
        *,
        game_data_url: Optional[str] = None,
        practice_url: Optional[str] = None,
        best_record_url: Optional[str] = None,
        year: Optional[str | int] = None,
        cache_dir: Optional[str] = None,
        fixture_dir: Optional[str] = None,
        request_delay: float = 0.25,
    ):
        inferred_year = year if year is not None else (_extract_year_from_ctsa_url(game_data_url) if game_data_url else None)
        resolved_game_data_url = _validate_ctsa_url(game_data_url or ctsa_game_data_url(year=inferred_year))
        resolved_practice_url = _validate_ctsa_url(practice_url or ctsa_practice_url(year=inferred_year))
        resolved_best_record_url = _validate_ctsa_url(best_record_url or ctsa_best_record_url(year=inferred_year))

        # Keep cache_dir=None on SessionAPIHandler so CTSAAPIHandler does not
        # write duplicate URL-named cache files alongside fixture-named caches.
        super().__init__(base_url="https://ctsa.utk.com.tw", init_url=resolved_game_data_url, cache_dir=None)
        self.year = inferred_year
        self.game_data_url = resolved_game_data_url
        self.practice_url = resolved_practice_url
        self.best_record_url = resolved_best_record_url
        self.fixture_dir = Path(fixture_dir) if fixture_dir else None
        self._cache_path = Path(cache_dir) if cache_dir else None
        self.request_delay = max(0.0, float(request_delay))
        self._has_made_live_request = False

        # Set browser-like defaults to reduce 403/anti-bot blocks.
        self.session.headers.update(_ctsa_default_headers(referer=None))

    def _read_text_file(self, path: Path) -> Optional[str]:
        if not path.exists():
            return None
        return path.read_text(encoding="utf-8", errors="ignore")

    def _read_fixture_html(self, fixture_name: str) -> Optional[str]:
        if not self.fixture_dir:
            return None
        return self._read_text_file(safe_output_path(self.fixture_dir, fixture_name, fallback="fixture.html"))

    def _read_cache_html(self, cache_name: str) -> Optional[str]:
        if not self._cache_path:
            return None
        return self._read_text_file(safe_output_path(self._cache_path, cache_name, fallback="cache.html"))

    def _write_cache_html(self, cache_name: str, html: str) -> None:
        if not self._cache_path:
            return
        self._cache_path.mkdir(parents=True, exist_ok=True)
        safe_output_path(self._cache_path, cache_name, fallback="cache.html").write_text(html, encoding="utf-8")

    def _fetch_html_fixture_or_network(
        self,
        *,
        url: str,
        fixture_name: str,
        method: str = "GET",
        form_data: Optional[Dict[str, str]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> str:
        fixture_html = self._read_fixture_html(fixture_name)
        if fixture_html is not None:
            return fixture_html

        cache_html = self._read_cache_html(fixture_name)
        if cache_html is not None:
            return cache_html

        safe_url = _validate_ctsa_url(url)

        if method.upper() == "POST":
            if form_data is None:
                raise ValueError("POST requires form_data")
            html = self.post_form_html(safe_url, data=form_data, headers=headers)
        else:
            html = self.fetch_html(safe_url, headers=headers)

        self._write_cache_html(fixture_name, html)
        return html

    def get_game_data_html(self) -> str:
        return self._fetch_html_fixture_or_network(
            url=self.game_data_url,
            fixture_name="game_data_initial.html",
            method="GET",
            headers=_ctsa_default_headers(referer=None),
        )

    def get_meets(self) -> List[Meet]:
        html = self.get_game_data_html()
        soup = BeautifulSoup(html, "lxml")
        mapping = ctsa_soup_parse_meets(soup)

        out: List[Meet] = [Meet(id=str(tid), name=str(name)) for tid, name in mapping.items()]
        # Deterministic ordering
        out.sort(key=lambda t: int(t.id) if str(t.id).isdigit() else str(t.id))
        return out

    def get_base_form_data(self) -> Dict[str, str]:
        html = self.get_game_data_html()
        soup = BeautifulSoup(html, "lxml")
        return ctsa_soup_parse_game_data_form(soup)

    def get_meet_events_html(self, meet_id: str) -> str:
        base_form_data = self.get_base_form_data()
        form_data = base_form_data.copy()
        form_data["ctl00$ContentPlaceHolder1$DD_Activity_ID"] = str(meet_id)
        form_data["__SCROLLPOSITIONY"] = "1"
        safe_meet_id = sanitize_filename(str(meet_id), fallback="meet", strip_dirs=True)

        return self._fetch_html_fixture_or_network(
            url=self.game_data_url,
            fixture_name=f"game_data_activity_{safe_meet_id}.html",
            method="POST",
            form_data=form_data,
            headers=_ctsa_default_headers(referer=self.game_data_url),
        )

    def get_meet_events_table(self, meet_id: str) -> pd.DataFrame:
        html = self.get_meet_events_html(meet_id)
        soup = BeautifulSoup(html, "lxml")
        return ctsa_soup_parse_meet_events_table(soup)

    def fetch_report_score_page(self, report_url: str) -> CTSAReportScorePage:
        """Fetch and parse a CTSA Report_Score page, returning the parser instance."""
        safe_report_url = _validate_ctsa_url(report_url)
        report_id = _extract_report_score_id(safe_report_url)
        fixture_name = f"report_score_id_{report_id}.html" if report_id else "report_score_unknown.html"

        # Report pages are the most likely to return 403 unless we provide a
        # browser-like UA and a plausible referer.
        html = self._fetch_html_fixture_or_network(
            url=safe_report_url,
            fixture_name=fixture_name,
            method="GET",
            headers=_ctsa_default_headers(referer=self.game_data_url),
        )
        return CTSAReportScorePage(html).parse()

    def get_practice_html(self) -> str:
        return self._fetch_html_fixture_or_network(
            url=self.practice_url,
            fixture_name="practice_initial.html",
            method="GET",
            headers=_ctsa_default_headers(referer=None),
        )

    def get_practice_meets(self) -> List[Meet]:
        html = self.get_practice_html()
        soup = BeautifulSoup(html, "lxml")
        mapping = ctsa_soup_parse_meets(soup)

        out: List[Meet] = [Meet(id=str(tid), name=str(name)) for tid, name in mapping.items()]
        out.sort(key=lambda t: int(t.id) if str(t.id).isdigit() else str(t.id))
        return out

    def get_program_links(self, meet_id: str, output_dir: Path) -> Path:
        """Extract program links (formerly heat sheets) and save to a text file."""
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # 1. Get initial state and meet info
        html = self.get_practice_html()
        soup = BeautifulSoup(html, "lxml")
        
        # Get meet name for filename
        meets_map = ctsa_soup_parse_meets(soup)
        meet_name = meets_map.get(str(meet_id), f"Meet_{meet_id}")
        safe_meet_name = _ctsa_safe_filename(meet_name)
        
        # Base form data
        form_data = ctsa_soup_parse_game_data_form(soup)
        form_data["ctl00$ContentPlaceHolder1$DD_Activity_ID"] = str(meet_id)
        
        # Button config
        buttons = [
            ("ctl00$ContentPlaceHolder1$Button1", "職員選手名冊"),
            ("ctl00$ContentPlaceHolder1$Button2", "分項編配表"),
            ("ctl00$ContentPlaceHolder1$Button3", "賽程表"),
            ("ctl00$ContentPlaceHolder1$Button4", "人數項目統計表"),
        ]
        
        links = {}
        
        for btn_key, btn_name in buttons:
            payload = form_data.copy()
            payload[btn_key] = btn_name
            
            current_payload = payload.copy()
            for other_key, _ in buttons:
                if other_key != btn_key and other_key in current_payload:
                    del current_payload[other_key]
            
            print(f"Fetching link for {btn_name} ({meet_name})...")
            
            try:
                # The response is HTML containing window.open(...)
                self._throttle()
                resp = self.session.post(
                    self.practice_url,
                    data=current_payload,
                    headers=_ctsa_default_headers(referer=self.practice_url),
                    timeout=30,
                )
                resp.raise_for_status()
                
                # Extract URL from window.open('...')
                # Pattern: window.open('public/rbook/RBook_CTSA_2.aspx?id=0B&Activity_ID=166','',',,,,,,,')
                match = re.search(r"window\.open\('([^']+)'", resp.text)
                if match:
                    relative_url = match.group(1)
                    full_url = _validate_ctsa_url(requests.compat.urljoin(self.practice_url, relative_url))
                    links[btn_name] = full_url
                    print(f"  Found: {full_url}")
                else:
                    print(f"  Warning: No window.open link found for {btn_name}")
                    
            except Exception as e:
                print(f"  Error getting link for {btn_name}: {e}")
                
        # Save to text file
        filename = f"{safe_meet_name}_program.txt"
        out_path = safe_output_path(output_dir, filename, fallback="ctsa_program.txt")
        
        with open(out_path, "w", encoding="utf-8") as f:
            for name, url in links.items():
                f.write(f"{name}: {url}\n")
                
        return out_path

    def get_best_record_html(self, method: str = "GET", form_data: Optional[Dict[str, str]] = None) -> str:
        return self._fetch_html_fixture_or_network(
            url=self.best_record_url,
            # We don't cache post requests with a distinct name here since params change,
            # but for simplicity we rely on the session if not mocked.
            fixture_name="best_record_initial.html" if method == "GET" else "best_record_post.html",
            method=method,
            form_data=form_data,
            headers=_ctsa_default_headers(referer=self.best_record_url),
        )

    def get_best_record_activities(self) -> Dict[str, str]:
        html = self.get_best_record_html()
        soup = BeautifulSoup(html, "lxml")
        return ctsa_soup_parse_meets(soup, tag_select_name="ctl00$ContentPlaceHolder1$DD_Activity_ID")

    def get_best_record_levels(self, activity_id: str) -> dict:
        html = self.get_best_record_html(method="GET")
        soup = BeautifulSoup(html, "lxml")
        form_data = ctsa_soup_parse_best_record_form(soup)
        
        # Trigger an asynchronous postback for Activity change
        form_data["__EVENTTARGET"] = "ctl00$ContentPlaceHolder1$DD_Activity_ID"
        form_data["__EVENTARGUMENT"] = ""
        form_data["ctl00$ContentPlaceHolder1$DD_Activity_ID"] = activity_id
        
        # Discard any button that might falsely trigger a data query
        for key in list(form_data.keys()):
            if "Button" in key:
                del form_data[key]
                
        # Do not use cached fixture name here since we are doing dynamic POSTs
        post_html = self._fetch_html_fixture_or_network(
            url=self.best_record_url,
            fixture_name="best_record_levels.html",
            method="POST",
            form_data=form_data,
            headers=_ctsa_default_headers(referer=self.best_record_url),
        )
        soup2 = BeautifulSoup(post_html, "lxml")
        
        level_select_name = None
        levels = {}
        for sel in soup2.find_all("select"):
            name = sel.get("name", "")
            if "DD_Race" in name:
                level_select_name = name
                break
                
        if level_select_name:
            for option in soup2.find("select", {"name": level_select_name}).find_all("option"):
                if option.get("value"):
                    levels[option.get("value")] = option.text.strip()
                    
        has_gender_select = soup2.find("select", {"name": "ctl00$ContentPlaceHolder1$DropDownList1"}) is not None
        
        return {
            "level_select_name": level_select_name,
            "levels": levels,
            "has_gender_select": has_gender_select,
            "base_form": ctsa_soup_parse_best_record_form(soup2)
        }

    def get_best_record_table(self, base_form: dict, activity_id: str, activity_name: str, level_select_name: Optional[str], level_id: str, level_name: str, has_gender_select: bool, sex_id: Optional[str]) -> pd.DataFrame:
        form_data = base_form.copy()
        form_data["__EVENTTARGET"] = ""
        form_data["__EVENTARGUMENT"] = ""
        form_data["ctl00$ContentPlaceHolder1$DD_Activity_ID"] = activity_id
        
        if level_select_name:
            form_data[level_select_name] = level_id
            
        if has_gender_select and sex_id is not None:
            form_data["ctl00$ContentPlaceHolder1$DropDownList1"] = sex_id
            
        form_data["ctl00$ContentPlaceHolder1$Button1"] = "查詢"
        
        # Disable caching for search results
        if self._cache_path:
            old_cache = self._cache_path
            self._cache_path = None
        
        try:
            post_html = self._fetch_html_fixture_or_network(
                url=self.best_record_url,
                fixture_name="best_record_search.html",
                method="POST",
                form_data=form_data,
                headers=_ctsa_default_headers(referer=self.best_record_url),
            )
            soup2 = BeautifulSoup(post_html, "lxml")
            return ctsa_soup_parse_best_record_table(soup2, activity_name, level_name)
        finally:
            if 'old_cache' in locals():
                self._cache_path = old_cache

    def get_team_inquiry_viewstate(self, activity_id: str) -> dict:
        url = ctsa_team_inquiry_url(activity_id=activity_id, year=self.year)
        safe_activity_id = sanitize_filename(str(activity_id), fallback="activity", strip_dirs=True)
        html = self._fetch_html_fixture_or_network(
            url=url,
            fixture_name=f"team_inquiry_{safe_activity_id}_initial.html",
            method="GET",
            headers=_ctsa_default_headers(referer=self.game_data_url),
        )
        soup = BeautifulSoup(html, "lxml")
        form_data, options_map = ctsa_soup_parse_team_inquiry_form(soup)
        return {
            "form_data": form_data,
            "options_map": options_map,
            "url": url
        }

    def post_team_inquiry_results(
        self,
        url: str,
        form_data: dict,
        max_pages: Optional[int] = DEFAULT_TEAM_INQUIRY_MAX_PAGES,
    ) -> pd.DataFrame:
        current_url = _validate_ctsa_url(url)
        effective_max_pages = (
            max_pages
            if max_pages is not None and max_pages > 0
            else DEFAULT_TEAM_INQUIRY_MAX_PAGES
        )

        payload = form_data.copy()
        payload["__EVENTTARGET"] = ""
        payload["__EVENTARGUMENT"] = ""
        payload["ctl00$ContentPlaceHolder1$Btn_Search"] = "查 詢"
        if "ctl00$ContentPlaceHolder1$Btn_Clear" in payload:
            del payload["ctl00$ContentPlaceHolder1$Btn_Clear"]
        
        # Disable caching for search results
        if self._cache_path:
            old_cache = self._cache_path
            self._cache_path = None
            
        try:
            all_dfs = []
            current_page = 1
            
            while True:
                post_html = self._fetch_html_fixture_or_network(
                    url=current_url,
                    fixture_name=f"team_inquiry_search_p{current_page}.html",
                    method="POST",
                    form_data=payload,
                    headers=_ctsa_default_headers(referer=current_url),
                )
                soup = BeautifulSoup(post_html, "lxml")
                df = ctsa_soup_parse_team_inquiry_table(soup)
                
                if df.empty:
                    break
                all_dfs.append(df)
                
                if current_page >= effective_max_pages:
                    break
                
                # Check for next page
                next_page_arg = f"Page${current_page + 1}"
                next_page_link = None
                for a in soup.find_all('a'):
                    href = a.get('href', '')
                    if 'doPostBack' in href and next_page_arg in href:
                        next_page_link = a
                        break
                        
                if not next_page_link:
                    break
                    
                # Setup payload for next page
                match = re.search(r"__doPostBack\('(.*?)','", next_page_link['href'])
                target = match.group(1) if match else "ctl00$ContentPlaceHolder1$GV_Race"
                
                for hidden in soup.find_all('input', type='hidden'):
                    if hidden.get('name') in ['__VIEWSTATE', '__VIEWSTATEGENERATOR', '__EVENTVALIDATION', '__VIEWSTATEENCRYPTED']:
                        payload[hidden.get('name')] = hidden.get('value', '')
                        
                payload["__EVENTTARGET"] = target
                payload["__EVENTARGUMENT"] = next_page_arg
                if "ctl00$ContentPlaceHolder1$Btn_Search" in payload:
                    del payload["ctl00$ContentPlaceHolder1$Btn_Search"]
                    
                # Update URL from form action while enforcing CTSA origin allowlist
                form = soup.find('form')
                if form and form.get('action'):
                    candidate_url = requests.compat.urljoin(current_url, form.get('action'))
                    current_url = _validate_ctsa_url(candidate_url)
                    
                current_page += 1

            if not all_dfs:
                return pd.DataFrame()
                
            return pd.concat(all_dfs, ignore_index=True)
        finally:
            if 'old_cache' in locals():
                self._cache_path = old_cache


def _extract_report_score_id(url: str) -> Optional[str]:
    m = re.search(r"[?&]id=(\d+)", url)
    return m.group(1) if m else None


def ctsa_results_to_standard_schema(df_raw: pd.DataFrame, *, meet_name: str) -> pd.DataFrame:
    """Second-level normalization: returns the unified 9-column CSV schema."""
    return standardize_result_df(df_raw, meet_name=str(meet_name), normalize_time=True)


def ctsa_team_results_to_standard_schema(df_raw: pd.DataFrame, *, meet_name: str) -> pd.DataFrame:
    """Normalize CTSA team/athlete inquiry results into the unified 9-column CSV schema."""
    return standardize_result_df(df_raw, meet_name=str(meet_name), normalize_time=True)


def _ctsa_safe_filename(name: str) -> str:
    return sanitize_filename(name, fallback="ctsa_output")


def download_meet_to_origin(
    handler: CTSAAPIHandler,
    meet_id: str,
    output_dir: Path,
    event_id: Optional[str] = None,
    verbose: bool = True
) -> Path:
    """Download meet data to filesystem in standardized origin format.
    
    Structure:
        {output_dir}/{meet_name}_{meet_id}/
            {level_name}/
                {event_name}_{event_id}/
                    report.html
                    metadata.json
                    results.csv

    Args:
        handler: CTSAAPIHandler instance
        meet_id: Meet ID
        output_dir: Output base directory
        event_id: Optional event ID to filter
        verbose: Print progress
    
    Returns:
        Path to the specific meet directory in origin.
    """
    import json
    
    # Get meet info
    meets = handler.get_meets()
    meet = next((t for t in meets if t.id == meet_id), None)
    meet_name = meet.name if meet else f"Meet_{meet_id}"
    
    safe_meet_id = sanitize_filename(str(meet_id), fallback="meet", strip_dirs=True)
    meet_dir_name = f"{_ctsa_safe_filename(meet_name)}_{safe_meet_id}"
    meet_dir = safe_output_path(output_dir, meet_dir_name, fallback=f"meet_{safe_meet_id}")
    meet_dir.mkdir(parents=True, exist_ok=True)
    
    if verbose:
        print(f"Downloading meet {meet_name} to {meet_dir}")

    # Fetch event list
    df_events = handler.get_meet_events_table(meet_id)
    
    if df_events.empty:
        if verbose: print("No events found.")
        return meet_dir

    for _, row in df_events.iterrows():
        eid = str(row.get("賽程編號", ""))
        url = row.get("成績報告")
        
        if event_id and eid != str(event_id):
            continue
            
        if not url:
            continue
            
        try:
            report = handler.fetch_report_score_page(url)
            
            # Extract metadata
            level_name = report.metadata.age_level or "Unknown"
            evt_name = report.metadata.event_name or f"Event_{eid}"
            safe_eid = sanitize_filename(eid, fallback="event", strip_dirs=True)
            
            # Hierarchy: Meet -> Level -> Event
            level_dir = safe_output_path(meet_dir, level_name, fallback="Unknown", strip_dirs=True)
            level_dir.mkdir(exist_ok=True)
            
            event_dir_name = f"{_ctsa_safe_filename(evt_name)}_{safe_eid}"
            event_dir = safe_output_path(level_dir, event_dir_name, fallback=f"Event_{safe_eid}", strip_dirs=True)
            event_dir.mkdir(exist_ok=True)
            
            # Save files
            (event_dir / "report.html").write_text(report.html_content, encoding="utf-8")
            
            meta_dict = report.metadata.to_dict()
            meta_dict["url"] = url
            meta_dict["meet_id"] = meet_id
            meta_dict["meet_name"] = meet_name
            (event_dir / "metadata.json").write_text(json.dumps(meta_dict, ensure_ascii=False, indent=2), encoding="utf-8")
            
            report.to_csv(str(event_dir / "results.csv"))
            
            if verbose:
                # print(f"  Saved Event {eid}: {evt_name}")
                pass
                
        except Exception as e:
            if verbose:
                print(f"  Error fetching event {eid}: {e}")
                
    return meet_dir


def combine_from_origin(input_dir: Path) -> pd.DataFrame:
    """Combine results from origin directory into a single standardized DataFrame."""
    import json, os

    collected: list[tuple[int, str, pd.DataFrame]] = []

    for root, dirs, files in os.walk(input_dir):
        dirs.sort()
        if "metadata.json" in files and "results.csv" in files:
            try:
                root_path = Path(root)
                metadata_path = root_path / "metadata.json"
                results_path = root_path / "results.csv"

                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                meet_name = metadata.get("meet_name", "CTSA Meet")
                raw_idx = str(metadata.get("event_index", "")).strip()
                event_order = int(raw_idx) if raw_idx.isdigit() else 10**9

                results_df = pd.read_csv(results_path, encoding="utf-8-sig")

                if results_df.empty:
                    continue

                std_df = ctsa_results_to_standard_schema(results_df, meet_name=meet_name)
                collected.append((event_order, str(root_path), std_df))

            except Exception as e:
                print(f"Error processing {root}: {e}")
                continue

    if not collected:
        return pd.DataFrame()

    collected.sort(key=lambda item: (item[0], item[1]))
    return pd.concat([item[2] for item in collected], ignore_index=True)
