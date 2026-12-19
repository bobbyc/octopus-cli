"""crawler.tycs

Taoyuan City Sports Result Crawler

This module provides a crawler for Taoyuan City Sports competition results.
URL: http://search.taoyuansport.org.tw/{year}/{id}/
"""

from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple
from bs4 import BeautifulSoup
import pandas as pd
import requests
import urllib.parse
from .session_api import SessionAPIHandler
from .time import df_standardize_time_record

TYCS_BASE_URL_TEMPLATE = "http://search.taoyuansport.org.tw/{year}/{id}"

@dataclass
class TycsEvent:
    id: str  # The Raceitemid
    name: str # e.g. "50公尺自由式"
    report_id: str # The group report ID

@dataclass
class TycsGroup:
    name: str
    report_id: str

class TycsAPIHandler(SessionAPIHandler):
    """
    API handler for Taoyuan City Sports competition data.
    """

    def __init__(self, year: str = "115", competition_id: str = "1150129mds", cache_dir: Optional[str] = None):
        self.year = year
        self.competition_id = competition_id
        base_url = TYCS_BASE_URL_TEMPLATE.format(year=year, id=competition_id)
        # Init URL is the main page
        init_url = f"{base_url}/"
        super().__init__(base_url=base_url, init_url=init_url, cache_dir=cache_dir)

    def fetch_html(self, url: str, timeout: int = 30, headers: Optional[Dict[str, str]] = None) -> str:
        """Override to force Big5 encoding."""
        self._ensure_session()
        response = self.session.get(url, timeout=timeout, headers=headers)
        response.raise_for_status()
        response.encoding = 'big5'
        return response.text

    def get_groups(self) -> List[TycsGroup]:
        """
        Return the list of swimming groups from the main page.
        """
        html = self.fetch_html(self.init_url)
        return parse_groups_from_html(html)

    def get_events(self, group: TycsGroup) -> List[TycsEvent]:
        """
        Fetch list of events for a specific group.
        """
        url = f"{self.base_url}/score/scoreformat4.asp?report={group.report_id}"
        html = self.fetch_html(url)
        return parse_events_from_html(html, group.report_id)

    def get_results(self, event: TycsEvent) -> Optional[pd.DataFrame]:
        """
        Fetch results for a specific event.
        """
        # URL for form submission
        url = f"{self.base_url}/score/showscoreformat4.asp"
        
        # We need to know what Runid to send.
        # Based on subagent, there is a Runid input.
        # Let's first fetch the form page again to find default values (e.g. hidden Runid)
        # Optimization: We already fetched it in get_events. 
        # But we need to be sure about Runid.
        # Usually it's "決賽" or similar.
        # Let's try to fetch the form page again to get the "Runid" value.
        
        form_page_url = f"{self.base_url}/score/scoreformat4.asp?report={event.report_id}"
        html = self.fetch_html(form_page_url)
        if not html:
            return None
            
        soup = BeautifulSoup(html, "html.parser")
        
        # Prepare payload
        payload = {
            "Raceitemid": event.id,
            "Sort": "2", # 2 = result
            "Sure": "確定"
        }
        
        # Find other inputs (like Runid)
        # If Runid is a text input, we might need to take its default value.
        # If it's a select, take the first option or specific one.
        
        # Search for Runid
        run_input = soup.find("input", {"name": "Runid"})
        if run_input:
            payload["Runid"] = run_input.get("value", "")
        else:
            # Maybe it's a select?
            run_select = soup.find("select", {"name": "Runid"})
            if run_select:
                options = run_select.find_all("option")
                # Prefer "決賽"
                final_opt = next((o for o in options if "決賽" in o.get_text()), None)
                if final_opt:
                    payload["Runid"] = final_opt.get("value")
                elif options:
                    payload["Runid"] = options[0].get("value")
                    
        # Encode payload to Big5 bytes
        byte_payload = {k: v.encode('big5') if isinstance(v, str) else v for k, v in payload.items()}
        
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Referer": form_page_url
        }
        
        try:
            response = self.session.post(url, data=byte_payload, headers=headers)
            response.raise_for_status()
            # Encoding check
            response.encoding = 'big5'
            
            return parse_result_table(response.text)
            
        except Exception as e:
            print(f"Error fetching results for {event.name}: {e}")
            return None

    def _parse_result_table(self, html: str) -> Optional[pd.DataFrame]:
        return parse_result_table(html)


def parse_groups_from_html(html: str) -> List[TycsGroup]:
    if not html:
        return []

    soup = BeautifulSoup(html, "html.parser")
    groups = []

    # Find tables containing "游泳賽" (Swimming)
    tables = soup.find_all("table")
    for table in tables:
        target_range = None # (start, end)
        
        # Phase 1: Identify "游泳賽" header column range
        for row in table.find_all("tr"):
            current_visual_idx = 0
            found = False
            cells = row.find_all(["td", "th"])
            for cell in cells:
                try:
                    colspan = int(cell.get("colspan", 1))
                except ValueError:
                    colspan = 1
                    
                text = cell.get_text(strip=True)
                if "游泳賽" in text:
                    target_range = (current_visual_idx, current_visual_idx + colspan)
                    found = True
                    break
                current_visual_idx += colspan
            if found:
                break
        
        if not target_range:
            continue

        start_range, end_range = target_range

        # Phase 2: Iterate rows again to extract links from target columns
        for row in table.find_all("tr"):
            current_visual_idx = 0
            cells = row.find_all(["td", "th"])
            for cell in cells:
                try:
                    colspan = int(cell.get("colspan", 1))
                except ValueError:
                    colspan = 1
                    
                cell_start = current_visual_idx
                cell_end = current_visual_idx + colspan
                
                # Check overlap with target range
                if cell_start < end_range and cell_end > start_range:
                    # Extract links
                    for a in cell.find_all("a", href=True):
                        href = a['href']
                        if "score/scoreformat4.asp?report=" in href:
                            group_name = a.get_text(strip=True)
                            parsed = urllib.parse.urlparse(href)
                            qs = urllib.parse.parse_qs(parsed.query)
                            report_id = qs.get("report", [""])[0]
                            
                            if report_id:
                                # Avoid duplicates
                                if not any(g.report_id == report_id for g in groups):
                                    groups.append(TycsGroup(name=group_name, report_id=report_id))
                                    
                current_visual_idx += colspan
    
    return groups

def parse_events_from_html(html: str, report_id: str) -> List[TycsEvent]:
    if not html:
        return []

    soup = BeautifulSoup(html, "html.parser")
    events = []

    # The first select is Raceitemid
    selects = soup.find_all("select")
    if not selects:
        return []
        
    race_select = selects[0] # Assuming first one is Raceitemid as per analysis
    if race_select.get("name") != "Raceitemid":
        # flexible search
        race_select = soup.find("select", {"name": "Raceitemid"})
    
    if not race_select:
        return []

    for option in race_select.find_all("option"):
        val = option.get("value")
        text = option.get_text(strip=True)
        if val:
            events.append(TycsEvent(id=val, name=text, report_id=report_id))

    return events

def parse_result_table(html: str) -> Optional[pd.DataFrame]:
    if not html:
        return None
        
    soup = BeautifulSoup(html, "html.parser")
    tables = soup.find_all("table")
    
    if not tables:
        # print("No tables found in response.")
        pass
    
    # The result table structure:
    # Headers: 類別, 賽序, 日期, 時間, 組別, 項目, 賽別, 分組, 道次, 單位, 號碼, 姓名, 成績, 名次, 註記, 報名或預賽
    
    for i, table in enumerate(tables):
        rows = table.find_all("tr")
        if not rows:
            continue
            
        # Check header
        header_row = rows[0]
        header_cells = [c.get_text(strip=True) for c in header_row.find_all(["th", "td"])]
        
        # Match 姓名 and 成績
        if "姓名" not in header_cells or "成績" not in header_cells:
            # print(f"Table {i} ignored. Header: {header_cells}")
            continue
        
        data = []
        for row in rows[1:]:
            cells = [c.get_text(strip=True) for c in row.find_all(["td", "th"])]
            if len(cells) == len(header_cells):
                data.append(cells)
            else:
                pass
        
        if data:
            return pd.DataFrame(data, columns=header_cells)
            
    return None

def tycs_convert_to_standard_schema(
    df: pd.DataFrame,
    event: TycsEvent,
    group: TycsGroup,
    competition_name: str
) -> pd.DataFrame:
    """
    Convert TYCS result DataFrame to standard CSV schema.
    """
    # Standard schema: 名次, 歲級, 項目, 姓名, 單位名稱, 比賽成績, 備註, 賽事
    
    # Mapping
    # TYCS: 類別, 賽序, 日期, 時間, 組別, 項目, 賽別, 分組, 道次, 單位, 號碼, 姓名, 成績, 名次, 註記, 報名或預賽
    
    # Clean columns
    df.columns = [c.strip() for c in df.columns]
    
    mapping = {
        "名次": "名次",
        "姓名": "姓名",
        "單位": "單位名稱",
        "成績": "比賽成績",
        "註記": "備註"
    }
    
    df = df.rename(columns=mapping)
    
    # Derived
    df["賽事"] = competition_name
    
    # Group (歲級). The table calls it "組別" sometimes? Or "類別"?
    # The subagent said "類別" (Category), "組別" (Group).
    # "組別" in table often matches "國小男甲組".
    # We can use the group passed in.
    df["歲級"] = group.name
    
    # Event (項目).
    # The table has "項目" column. We can use it or the event name.
    # Usually the table "項目" is "50公尺自由式".
    # Let's keep the table's "項目" if available, else derive.
    if "項目" not in df.columns:
        df["項目"] = event.name
    
    # Clean "姓名" (Name) - remove all whitespace
    if "姓名" in df.columns:
        df["姓名"] = df["姓名"].astype(str).str.replace(r'\s+', '', regex=True)
    
    # Clean "名次" (Rank). It might be empty or 0.
    
    # Filter columns
    standard_cols = ["名次", "歲級", "項目", "姓名", "單位名稱", "比賽成績", "備註", "賽事"]
    for col in standard_cols:
        if col not in df.columns:
            df[col] = ""
            
    df = df[standard_cols].copy()
    
    # Standardize Time
    df = df_standardize_time_record(df, column_name="比賽成績")
    
    return df
