from __future__ import annotations

import re
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urljoin

import pandas as pd
from bs4 import BeautifulSoup

from .session_api import SessionAPIHandler
from .tp_sport_report_score_page import TPSportReportScorePage


__all__ = [
    "TP_SPORT_CANONICAL_GAME_DATA_URL",
    "tpsport_game_data_url",
    "Race",
    "Tournament",
    "TPSportAPIHandler",
    "TP_SPORT_STANDARD_RESULT_COLUMNS",
    "tpsport_results_to_standard_schema",
]


TP_SPORT_CANONICAL_GAME_DATA_URL = "https://sport-tp.utk.com.tw/public/race/game_data.aspx"


def tpsport_game_data_url(*, year: Optional[str | int] = None) -> str:
    """Return the TP-SPORT game_data.aspx URL.

    - Default (year is None/empty): https://sport-tp.utk.com.tw/public/race/game_data.aspx
    - Year-specific (e.g. 113):     https://sport-tp.utk.com.tw/113/public/race/game_data.aspx
    """

    if year is None:
        return TP_SPORT_CANONICAL_GAME_DATA_URL

    year_str = str(year).strip()
    if not year_str:
        return TP_SPORT_CANONICAL_GAME_DATA_URL

    if not re.fullmatch(r"\d{1,3}", year_str):
        raise ValueError(f"Invalid TP-SPORT year: {year!r}")

    return f"https://sport-tp.utk.com.tw/{year_str}/public/race/game_data.aspx"


def _tpsport_default_headers(*, referer: Optional[str] = None) -> Dict[str, str]:
    headers: Dict[str, str] = {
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


TP_SPORT_STANDARD_RESULT_COLUMNS: List[str] = [
    "名次",
    "歲級",
    "項目",
    "id",
    "姓名",
    "單位名稱",
    "比賽成績",
    "備註",
    "賽事",
]


@dataclass(frozen=True)
class Race:
    """Represents the top-level race/sport selector (競賽種類).

    On https://sport-tp.utk.com.tw/public/race/game_data.aspx this is expected to be
    the select `DD_Race_07_ID` with options like 田徑/游泳.
    """

    id: str
    name: str


@dataclass(frozen=True)
class Tournament:
    id: str
    name: str


def _aspnet_form_hidden_inputs(soup: BeautifulSoup, *, form_name: str = "aspnetForm") -> Dict[str, str]:
    form = soup.find("form", {"name": form_name})
    if not form:
        return {}
    inputs = form.find_all("input")
    return {inp.get("name"): inp.get("value") for inp in inputs if inp.get("name")}


def _parse_races_dropdown(
    soup: BeautifulSoup,
    *,
    select_name: str = "ctl00$ContentPlaceHolder1$DD_Race_07_ID",
) -> Dict[str, str]:
    select = soup.find("select", {"name": select_name})
    if not select:
        return {}
    tournaments: Dict[str, str] = {}
    for option in select.find_all("option"):
        tid = (option.get("value") or "").strip()
        name = option.get_text(strip=True)
        if tid:
            tournaments[tid] = name
    return tournaments


# Backwards-compatible alias (older drafts called this a tournaments dropdown).
_parse_tournaments_dropdown = _parse_races_dropdown


def _extract_report_score_id(url: str) -> Optional[str]:
    m = re.search(r"[?&]id=(\d+)", url)
    return m.group(1) if m else None


def _safe_token(s: str) -> str:
    return re.sub(r"[^0-9A-Za-z]+", "_", s).strip("_")


def _find_events_table(soup: BeautifulSoup):
    # Try common IDs first (CTSA uses a GridView id).
    candidates = []
    for table_id in ["ctl00_ContentPlaceHolder1_GridView1", "GridView1"]:
        t = soup.find("table", id=table_id)
        if t is not None:
            return t

    # Fallback: pick the first table containing expected header text.
    for t in soup.find_all("table"):
        text = t.get_text(" ", strip=True)
        if "賽程編號" in text and ("成績" in text or "成績報告" in text):
            candidates.append(t)

    return candidates[0] if candidates else None


def tpsport_soup_parse_tournament_events_table(soup: BeautifulSoup, *, base_url: str) -> pd.DataFrame:
    table = _find_events_table(soup)
    if table is None:
        return pd.DataFrame(
            columns=["賽程編號", "開始時間", "競賽項目", "競賽項目url", "賽制", "檢錄單", "成績報告"]
        )

    # Read into dataframe
    df = pd.read_html(StringIO(str(table)), header=0)[0]

    # Ensure url columns exist and have a dtype that can accept string assignments.
    for col in ["競賽項目url", "檢錄單", "成績報告"]:
        if col not in df.columns:
            df[col] = ""
        # Some columns may be inferred as float64 due to NaN; force object dtype.
        df[col] = df[col].fillna("").astype(object)

    # Walk HTML rows to collect links
    for i, row in enumerate(table.find_all("tr")):
        if i == 0:
            continue

        hrefs = row.find_all("a")
        if not hrefs:
            continue

        href_event = hrefs[0].get("href")
        href_handbook = None
        href_report = None

        for a in hrefs[1:]:
            h = a.get("href")
            if not h:
                continue
            if "Report_Score.aspx" in h:
                href_report = h
                continue
            if "Report_Sign" in h or "Sign" in h or "report_sign" in h:
                href_handbook = h
                continue

        # Fallbacks by position (legacy script expectation)
        if href_handbook is None and len(hrefs) >= 2:
            href_handbook = hrefs[1].get("href")
        if href_report is None and len(hrefs) >= 3:
            href_report = hrefs[2].get("href")

        # Derive report from rsid if needed
        if href_report is None and href_event:
            m = re.search(r"[?&]rsid=(\d+)", str(href_event))
            if m:
                href_report = f"Report_Score.aspx?id={m.group(1)}"

        loc = i - 1
        if href_event:
            df.loc[loc, "競賽項目url"] = urljoin(base_url, href_event)
        if href_handbook:
            df.loc[loc, "檢錄單"] = urljoin(base_url, href_handbook)
        if href_report:
            df.loc[loc, "成績報告"] = urljoin(base_url, href_report)

    return df


class TPSportAPIHandler(SessionAPIHandler):
    """TP-SPORT crawler entrypoint (fixture-first, CTSA-style)."""

    def __init__(
        self,
        *,
        game_data_url: str = tpsport_game_data_url(year=None),
        cache_dir: Optional[str] = None,
        fixture_dir: Optional[str] = None,
    ):
        super().__init__(base_url="https://sport-tp.utk.com.tw", init_url=game_data_url, cache_dir=cache_dir)
        self.game_data_url = game_data_url
        self.fixture_dir = Path(fixture_dir) if fixture_dir else None
        self._cache_path = Path(cache_dir) if cache_dir else None

        self.session.headers.update(_tpsport_default_headers(referer=None))

    def _read_text_file(self, path: Path) -> Optional[str]:
        if not path.exists():
            return None
        return path.read_text(encoding="utf-8", errors="ignore")

    def _read_fixture_html(self, fixture_name: str) -> Optional[str]:
        if not self.fixture_dir:
            return None
        return self._read_text_file(self.fixture_dir / fixture_name)

    def _read_cache_html(self, cache_name: str) -> Optional[str]:
        if not self._cache_path:
            return None
        return self._read_text_file(self._cache_path / cache_name)

    def _write_cache_html(self, cache_name: str, html: str) -> None:
        if not self._cache_path:
            return
        self._cache_path.mkdir(parents=True, exist_ok=True)
        (self._cache_path / cache_name).write_text(html, encoding="utf-8")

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

        if method.upper() == "POST":
            if form_data is None:
                raise ValueError("POST requires form_data")
            html = self.post_form_html(url, data=form_data, headers=headers)
        else:
            html = self.fetch_html(url, headers=headers)

        self._write_cache_html(fixture_name, html)
        return html

    def get_game_data_html(self) -> str:
        return self._fetch_html_fixture_or_network(
            url=self.game_data_url,
            fixture_name="game_data_initial.html",
            method="GET",
            headers=_tpsport_default_headers(referer=None),
        )

    def get_races(self) -> List[Race]:
        html = self.get_game_data_html()
        soup = BeautifulSoup(html, "lxml")
        mapping = _parse_races_dropdown(soup)
        out = [Race(id=str(rid), name=str(name)) for rid, name in mapping.items()]
        out.sort(key=lambda t: str(t.id))
        return out

    def get_tournaments(self) -> List[Race]:
        """Backwards-compatible alias.

        TP-SPORT currently exposes a top-level race/sport selector (田徑/游泳) at
        `DD_Race_07_ID`. Earlier drafts called these "tournaments".
        """

        return self.get_races()

    def get_base_form_data(self) -> Dict[str, str]:
        html = self.get_game_data_html()
        soup = BeautifulSoup(html, "lxml")
        return _aspnet_form_hidden_inputs(soup)

    def get_tournament_events_html(self, tournament_id: str, *, game_date: Optional[str] = None) -> str:
        """Fetch tournament events HTML.

        Default behavior (game_date is None): do NOT select DD_Game_Date, relying on
        the site default behavior that returns all dates.

        If game_date is provided: two-step POST is used (select tournament, then select date).
        """

        tour_select = "ctl00$ContentPlaceHolder1$DD_Race_07_ID"
        date_select = "ctl00$ContentPlaceHolder1$DD_Game_Date"

        base_form_data = self.get_base_form_data()
        form_data = base_form_data.copy()
        form_data[tour_select] = str(tournament_id)
        form_data[date_select] = ""
        form_data["__EVENTTARGET"] = tour_select
        form_data["__SCROLLPOSITIONY"] = "1"

        html = self._fetch_html_fixture_or_network(
            url=self.game_data_url,
            fixture_name=f"game_data_race_07_{_safe_token(str(tournament_id))}.html",
            method="POST",
            form_data=form_data,
            headers=_tpsport_default_headers(referer=self.game_data_url),
        )

        if game_date is None:
            return html

        # Step 2: select a specific date
        soup = BeautifulSoup(html, "lxml")
        step2_form = _aspnet_form_hidden_inputs(soup)
        step2_form[tour_select] = str(tournament_id)
        step2_form[date_select] = str(game_date)
        step2_form["__EVENTTARGET"] = date_select
        step2_form["__SCROLLPOSITIONY"] = "1"

        return self._fetch_html_fixture_or_network(
            url=self.game_data_url,
            fixture_name=(
                f"game_data_race_07_{_safe_token(str(tournament_id))}__date_{_safe_token(str(game_date))}.html"
            ),
            method="POST",
            form_data=step2_form,
            headers=_tpsport_default_headers(referer=self.game_data_url),
        )

    def get_tournament_events_table(self, tournament_id: str, *, game_date: Optional[str] = None) -> pd.DataFrame:
        html = self.get_tournament_events_html(tournament_id, game_date=game_date)
        soup = BeautifulSoup(html, "lxml")
        return tpsport_soup_parse_tournament_events_table(soup, base_url=self.game_data_url)

    def fetch_report_score_page(self, report_url: str) -> TPSportReportScorePage:
        report_id = _extract_report_score_id(report_url)
        fixture_name = f"report_score_id_{report_id}.html" if report_id else "report_score_unknown.html"

        html = self._fetch_html_fixture_or_network(
            url=report_url,
            fixture_name=fixture_name,
            method="GET",
            headers=_tpsport_default_headers(referer=self.game_data_url),
        )
        return TPSportReportScorePage(html).parse()


def tpsport_results_to_standard_schema(df_raw: pd.DataFrame, *, tournament_name: str) -> pd.DataFrame:
    """Second-level normalization: returns the required stable 8-column CSV schema."""

    df = df_raw.copy()

    # Ensure required columns exist (mapping layer responsibility)
    for col in ["名次", "歲級", "項目", "姓名", "單位名稱", "比賽成績", "備註", "id"]:
        if col not in df.columns:
            df[col] = ""

    df["賽事"] = str(tournament_name)

    # Clean double spaces and extract ID
    def _parse_name_id(val):
        s = str(val).strip()
        # "1234　Name" -> id="1234", name="Name"
        # "1234Name" -> id="1234", name="Name"
        
        # Regex: Start with 4 digits (Capture Group 1), then anything (Capture Group 2)
        m = re.match(r"^(\d{4})(.*)$", s)
        if m:
            _id, _name = m.group(1), m.group(2)
        else:
            _id, _name = "", s
            
        # Filter out double-byte space
        _name = _name.replace("　", "").strip()
        return _id, _name

    if not df.empty:
        parsed = df["姓名"].apply(_parse_name_id)
        # Unzip into two lists
        ids, names = zip(*parsed)
        df["id"] = ids
        df["姓名"] = names

    out = df[TP_SPORT_STANDARD_RESULT_COLUMNS].copy()

    out = out.fillna("")
    for c in out.columns:
        out[c] = out[c].astype(str)

    return out
