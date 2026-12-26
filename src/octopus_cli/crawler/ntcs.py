"""crawler.ntcs

New Taipei City Sports Result Crawler

This module provides a crawler for New Taipei City Sports competition results.
URL: https://sports.spnet.tw/stutea{year}/CMprocess.php
"""

from dataclasses import dataclass
from typing import List, Optional
from bs4 import BeautifulSoup
import pandas as pd
import urllib.parse
from .session_api import SessionAPIHandler
from .time import df_standardize_time_record
from octopus_cli.tool.schema import standardize_result_df
from octopus_cli.tool.url_safety import validate_identifier

# Base URL template for New Taipei City Sports sites
# Note: The year often changes in the URL path, e.g., stutea114
NTCS_BASE_URL_TEMPLATE = "https://sports.spnet.tw/stutea{year}"


@dataclass
class NTCSEvent:
    """Represents a swimming event in NTCS system."""
    name: str
    mitem: str  # URL encoded parameter for detail page
    group: str  # "男生組" or "女生組"
    date: str
    time: str


@dataclass
class NTCSResultRow:
    """Normalized swimming result row."""
    名次: str
    歲級: str
    項目: str
    姓名: str
    單位名稱: str
    比賽成績: str
    備註: str
    賽事: str


class NTCSAPIHandler(SessionAPIHandler):
    """
    API handler for New Taipei City Sports competition data.
    """

    def __init__(self, year: str = "114", cache_dir: Optional[str] = None, request_delay: float = 0.15):
        """
        Initialize the NTCS API handler.

        Args:
            year: Competition year (e.g., "114") used in URL.
            cache_dir: Optional cache directory.
            request_delay: Minimum delay in seconds between live HTTP requests.
        """
        self.year = validate_identifier(year, pattern=r"\d{1,3}", name="NTCS year")
        base_url = NTCS_BASE_URL_TEMPLATE.format(year=self.year)
        # Init URL isn't strictly necessary for session here but good practice
        init_url = f"{base_url}/CMprocess.php"
        super().__init__(base_url=base_url, init_url=init_url, cache_dir=cache_dir, request_delay=request_delay)

    def validate(self) -> bool:
        """
        Check if the competition URL for the configured year exists.
        
        Returns:
            True if the page exists (HTTP 200), False otherwise.
        """
        try:
            # We fetch the init_url which is the main CMprocess.php page
            response = self.session.get(self.init_url, timeout=10)
            return response.status_code == 200
        except Exception:
            return False

    def get_groups(self) -> List[str]:
        """
        Return the list of swimmer groups.
        Parses the CMprocess.php page to find groups associated with Swimming (游泳).
        """
        # Fetch the main page
        url = f"{self.base_url}/CMprocess.php"
        html = self.fetch_html(url)
        
        if not html:
            # Fallback to defaults if page fetch fails (robustness)
            return ["男生組", "女生組"]

        soup = BeautifulSoup(html, "html.parser")
        groups = set()
        
        # Find all links with mCat=游泳 (Swimming)
        # Note: hrefs might be URL encoded, so we check for 'mCat' and '游泳' (or encoded form)
        # %E6%B8%B8%E6%B3%B3 is "游泳"
        for a in soup.find_all("a", href=True):
            href = a['href']
            # Basic check if it's a query process link and relates to swimming
            if "qryprocess.php" in href and ("游泳" in href or "%E6%B8%B8%E6%B3%B3" in href):
                parsed = urllib.parse.urlparse(href)
                qs = urllib.parse.parse_qs(parsed.query)
                
                # Check mCat is Swimming
                m_cat = qs.get("mCat", [""])[0]
                if m_cat != "游泳" and m_cat != "%E6%B8%B8%E6%B3%B3":
                     # In case parse_qs doesn't handle encoding automatically or if it's mixed
                     # urllib usually handles standard encoded strings well
                     continue
                
                # Extract Group (mZu)
                m_zu = qs.get("mZu", [""])[0]
                
                # Ignore "全部" (All) or empty
                if m_zu and m_zu not in ["全部", "%E5%85%A8%E9%83%A8"]:
                    groups.add(m_zu)
        
        if not groups:
            # Fallback for 114 default behavior if parsing yields nothing (e.g. structure change)
            # Or if we want to support both
            return ["男生組", "女生組"]
            
        return list(groups)

    def get_events(self, group: str) -> List[NTCSEvent]:
        """
        Fetch list of events for a specific group.

        Args:
            group: Group name (e.g. "男生組")

        Returns:
            List of NTCSEvent objects.
        """
        # qryprocess.php?mDate=全部&mCat=游泳&mZu=男生組
        params = {
            "mDate": "全部",
            "mCat": "游泳",
            "mZu": group
        }
        query_string = urllib.parse.urlencode(params)
        url = f"{self.base_url}/qryprocess.php?{query_string}"

        html = self.fetch_html(url)
        return self._parse_event_list(html, group)

    def _parse_event_list(self, html: str, group: str) -> List[NTCSEvent]:
        """Parse HTML event list table."""
        if not html:
            return []

        soup = BeautifulSoup(html, "html.parser")
        # Look for table with border=3 (as per analysis) or generally available tables
        tables = soup.find_all("table")
        events = []

        for table in tables:
            rows = table.find_all("tr")
            if not rows:
                continue

            # Check header to confirm it's the right table
            header_cells = rows[0].find_all(["td", "th"])
            header_text = "".join([c.get_text() for c in header_cells])
            if "項目" not in header_text:
                continue

            for row in rows[1:]:
                cells = row.find_all("td")
                # Expected: [Date, Time, Item(Link), Venue, Remarks]
                if len(cells) < 3:
                    continue

                date_text = cells[0].get_text(strip=True)
                time_text = cells[1].get_text(strip=True)
                item_cell = cells[2]
                item_name = item_cell.get_text(strip=True)

                link = item_cell.find("a")
                if not link:
                    continue
                
                href = link.get("href")
                if not href or "qrydetailP.php" not in href:
                    continue

                # Extract mitem parameter from href
                parsed = urllib.parse.urlparse(href)
                qs = urllib.parse.parse_qs(parsed.query)
                mitem = qs.get("mitem", [""])[0]

                if not mitem:
                    continue

                events.append(NTCSEvent(
                    name=item_name,
                    mitem=mitem,
                    group=group,
                    date=date_text,
                    time=time_text
                ))

        return events

    def get_results(self, mitem: str) -> Optional[pd.DataFrame]:
        """
        Fetch results for a specific event item.

        Args:
            mitem: URL-encoded item string.

        Returns:
            DataFrame with raw result data.
        """
        # qrydetailP.php?mitem={mitem}
        # mitem needs to be adequately quoted if passed in url string, 
        # requests params usually handle it, but here we construct full url or use params
        params = {"mitem": mitem}
        qs = urllib.parse.urlencode(params)
        url = f"{self.base_url}/qrydetailP.php?{qs}"
        
        html = self.fetch_html(url)
        return self._parse_result_table(html)

    def _parse_result_table(self, html: str) -> Optional[pd.DataFrame]:
        """Parse the result detail table."""
        if not html:
            return None
            
        soup = BeautifulSoup(html, "html.parser")
        # There might be multiple tables, usually the one with results is the main one.
        # Based on analysis: headers include "組別", "道次", "姓名", "決賽成績" etc.
        
        tables = soup.find_all("table")
        for table in tables:
            rows = []
            tr_elements = table.find_all("tr")
            
            if not tr_elements:
                continue
                
            # Attempt to find header row
            header_row_index = -1
            for i, tr in enumerate(tr_elements):
                text = tr.get_text()
                if "姓名" in text and ("成績" in text or "決賽成績" in text):
                    header_row_index = i
                    break
            
            if header_row_index == -1:
                continue
                
            # Extract header
            header_cells = [c.get_text(strip=True) for c in tr_elements[header_row_index].find_all(["td", "th"])]
            
            # Extract data rows
            for tr in tr_elements[header_row_index+1:]:
                # Use separator=' ' to replace <br> with space for multi-line names (e.g. Relays)
                cells = [c.get_text(separator=' ', strip=True) for c in tr.find_all(["td", "th"])]
                if len(cells) == len(header_cells):
                    # Filter out empty or filler rows
                   if "".join(cells).strip():
                       rows.append(cells)
            
            if rows:
                return pd.DataFrame(rows, columns=header_cells)
                
        return None

def ntcs_convert_to_standard_schema(
    df: pd.DataFrame,
    event: NTCSEvent,
    competition_name: str
) -> pd.DataFrame:
    """Convert NTCS result DataFrame to the unified 9-column standard CSV schema."""
    out = df.copy()
    out.columns = [c.strip() for c in out.columns]
    if "決賽成績" in out.columns:
        out["比賽成績"] = out["決賽成績"]
    elif "參賽成績" in out.columns and "比賽成績" not in out.columns:
        out["比賽成績"] = out["參賽成績"]

    clean_event_name = event.name.replace(event.group, "").replace("游泳", "").strip()
    match_type = ""
    for suffix in ("計時決賽", "準決賽", "預賽", "決賽"):
        if clean_event_name.endswith(suffix):
            match_type = suffix
            clean_event_name = clean_event_name[: -len(suffix)].strip()
            break

    return standardize_result_df(
        out,
        meet_name=competition_name,
        age_level=event.group,
        event_name=clean_event_name,
        match_type=match_type,
        normalize_time=True,
    )
