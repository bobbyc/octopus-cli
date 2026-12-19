"""crawler.tsa

Tainan Swimming Association (TSA) Competition Data Crawler
https://www.tainanswim.com.tw/

This module provides typed interfaces for crawling swimming competition data from
the Tainan Swimming Association website. It follows the KCSAT architecture using
SessionAPIHandler but implements specific parsing logic for the TSA ASP pages.
"""

from dataclasses import dataclass
import re
from typing import List, Optional
from bs4 import BeautifulSoup
import pandas as pd

from .time import df_standardize_time_record
from .session_api import SessionAPIHandler


# TSA Base URL
TSA_BASE_URL = "https://www.tainanswim.com.tw"

__all__ = [
    'TSAAPIHandler',
    'Competition',
    'Event',
    'ResultRow',
    'TSA_BASE_URL',
    'parse_competitions_from_html',
    'parse_events_from_select',
    'parse_results_from_html',
    'fetch_all_results',
    'parse_total_pages_from_html',
]


@dataclass
class Competition:
    """Represents a swimming competition"""
    id: str
    name: str


@dataclass
class Event:
    """
    Represents a swimming event (項目) with its level (組別).
    In TSA, these are combined in the options (e.g., "1-國小低年級女子組 200公尺混合式")
    """
    id: str
    name: str
    level_name: str
    order_id: int


@dataclass
class ResultRow:
    """Normalized swimming result row matching existing CSV schema"""
    名次: str  # Rank
    歲級: str  # Age group/level
    項目: str  # Event name
    姓名: str  # Swimmer name
    單位名稱: str  # School/club
    比賽成績: str  # Time/score
    備註: str  # Remarks
    賽事: str  # Competition name


class TSAAPIHandler(SessionAPIHandler):
    """
    API handler for Tainan Swimming Association.
    """

    def __init__(self, cache_dir: Optional[str] = None):
        """Initialize the TSA API handler."""
        super().__init__(base_url=TSA_BASE_URL, cache_dir=cache_dir)

    def fetch_html(self, url: str, timeout: int = 30, headers: Optional[dict] = None) -> str:
        """
        Fetch HTML from URL with forced UTF-8 encoding.
        
        TSA website returns UTF-8 content but sometimes with headers that confuse
        requests/charset detection. We strictly enforce UTF-8.
        """
        # Check cache first
        cache_path = self._get_cache_path(url, extension=".html")
        if cache_path:
            cached_html = self._load_from_cache(cache_path, is_json=False)
            if cached_html is not None:
                return cached_html

        # Fetch from network
        self._ensure_session()
        response = self.session.get(url, timeout=timeout, headers=headers)
        response.raise_for_status()
        
        # Force UTF-8 encoding
        response.encoding = "utf-8"
        html = response.text

        # Save to cache
        if cache_path:
            self._save_to_cache(cache_path, html, is_json=False)

        return html

    def get_competitions(self) -> List[Competition]:
        """
        Fetch list of all available competitions from the history page.
        
        Note: The history page uses pagination, effectively we currently parse 
        the events visible on the first page or requested page. 
        For full history we might need to crawl pages (history.asp?page=N), 
        but for now we stick to the main list.
        """
        html = self.fetch_html(f"{self.base_url}/history.asp")
        
        # Parse total pages
        total_pages = parse_total_pages_from_html(html)
        
        # Get competitions from page 1
        all_competitions = parse_competitions_from_html(html)
        seen_ids = {c.id for c in all_competitions}
        
        # Fetch remaining pages if any
        for page in range(2, total_pages + 1):
            try:
                # Add delay or just fetch? 
                # history.asp?page=2
                page_html = self.fetch_html(f"{self.base_url}/history.asp?page={page}")
                page_competitions = parse_competitions_from_html(page_html)
                
                for comp in page_competitions:
                    if comp.id not in seen_ids:
                        all_competitions.append(comp)
                        seen_ids.add(comp.id)
                        
            except Exception as e:
                # Log error but continue with what we have
                # In real app logging, print to stderr if desired
                pass
                
        return all_competitions

    def get_events(self, competition_id: str) -> List[Event]:
        """
        Fetch events for a competition.
        
        The events are embedded in a select element on the detail page.
        """
        url = f"{self.base_url}/history_detail.asp?id={competition_id}"
        html = self.fetch_html(url)
        return parse_events_from_select(html)

    def get_results(self, competition: Competition, event: Event) -> Optional[pd.DataFrame]:
        """
        Fetch results for a specific event.
        Returns a DataFrame with standardized columns.
        """
        url = f"{self.base_url}/history_detail.asp?id={competition.id}&g_id={event.id}"
        html = self.fetch_html(url)
        
        # Parse the raw results table
        raw_df = parse_results_from_html(html)
        if raw_df is None or raw_df.empty:
            return None

        # Convert to standardized schema
        return self._standardize_results(raw_df, competition, event)

    def _standardize_results(self, df: pd.DataFrame, competition: Competition, event: Event) -> pd.DataFrame:
        """
        Convert raw TSA results DataFrame to standardized schema.
        TSA columns usually: [單位, 姓名, 組別/水道, 名次, 比賽成績, 備註]
        """
        # Map TSA columns to standardized names
        column_mapping = {
            "單位": "單位名稱",
            "姓名": "姓名",
            "名次": "名次",
            "比賽成績": "比賽成績",
            "備註": "備註",
        }
        
        df = df.rename(columns=column_mapping)
        
        # Add metadata columns
        df["歲級"] = event.level_name
        df["項目"] = event.name
        df["賽事"] = competition.name
        
        # Ensure '備註' exists
        if "備註" not in df.columns:
            df["備註"] = ""
            
        # Standardize column order
        required_cols = ["名次", "歲級", "項目", "姓名", "單位名稱", "比賽成績", "備註", "賽事"]
        
        # Filter only available columns (some might be missing from raw if table changes)
        # But we must have the core ones to be useful
        available_cols = [c for c in required_cols if c in df.columns]
        df = df[available_cols]
        
        # Standardize time format
        if "比賽成績" in df.columns:
            # Fix invalid time format "99:99.99" which indicates no time/disqualified in some cases
            df.loc[df["比賽成績"] == "99:99.99", "比賽成績"] = ""
            df = df_standardize_time_record(df, column_name="比賽成績")
            
        return df


def parse_competitions_from_html(html: str) -> List[Competition]:
    """
    Parse competition list from history.asp table.
    Links are like: <a href="history_detail.asp?id=59">114年臺南市市長盃短水道游泳錦標賽</a>
    """
    soup = BeautifulSoup(html, "html.parser")
    competitions = []
    
    # Looking for links to history_detail.asp inside the main content table
    # The structure is a bit nested tables. We search for all 'a' tags pointing to history_detail.asp
    links = soup.find_all("a", href=lambda href: href and "history_detail.asp?id=" in href)
    
    seen_ids = set()
    
    for link in links:
        href = link.get("href")
        match = re.search(r"id=(\d+)", href)
        if not match:
            continue
            
        comp_id = match.group(1)
        if comp_id in seen_ids:
            continue
            
        name = link.get_text(strip=True)
        if not name:
            continue
            
        competitions.append(Competition(id=comp_id, name=name))
        seen_ids.add(comp_id)
        
    return competitions


def parse_events_from_select(html: str) -> List[Event]:
    """
    Parse events from the <select id="contest_detail"> options.
    Option text format: "{Order}-{Level} {EventName}"
    e.g. "1-國小低年級女子組 200公尺混合式"
    """
    soup = BeautifulSoup(html, "html.parser")
    select = soup.find("select", id="contest_detail")
    
    events = []
    if not select:
        return events
        
    for option in select.find_all("option"):
        value = option.get("value")
        # Ignore default "Select event" option (value usually 0)
        if not value or value == "0":
            continue
            
        text = option.get_text(strip=True)
        
        # Parse Text: "1-國小低年級女子組 200公尺混合式"
        # Regex: Start with digits, then -, then Level group (lazy), then space, then Event name
        match = re.match(r"^(\d+)-(.+?)\s+(.+)$", text)
        
        if match:
            order_id = int(match.group(1))
            level_name = match.group(2).strip()
            event_name = match.group(3).strip()
            
            events.append(Event(
                id=value,
                name=event_name,
                level_name=level_name,
                order_id=order_id
            ))
        else:
            # Fallback if format doesn't match exactly (e.g. maybe no space or different format)
            # Just put whole text as name if parsing fails
            events.append(Event(
                id=value,
                name=text,
                level_name="",
                order_id=0
            ))
            
    return events



def parse_total_pages_from_html(html: str) -> int:
    """
    Parse total pages from the JumpMenu select element.
    <select name="JumpMenu" id="JumpMenu"> ... <option value="5">第 5 頁</option> </select>
    Defaults to 1 if not found.
    """
    soup = BeautifulSoup(html, "html.parser")
    select = soup.find("select", id="JumpMenu")
    
    if not select:
        return 1
        
    max_page = 1
    for option in select.find_all("option"):
        try:
            val = int(option.get("value", 0))
            if val > max_page:
                max_page = val
        except ValueError:
            continue
            
    return max_page


def parse_results_from_html(html: str) -> Optional[pd.DataFrame]:
    """
    Parse the results table from the detail page.
    Table is usually the one with blue header background or identified by content.
    Headers: 單位, 姓名, 組別/水道, 名次, 比賽成績, 備註
    """
    if not html or html.strip() == "":
        return None

    soup = BeautifulSoup(html, "html.parser")
    
    # The results table usually has these headers
    target_headers_set = {"單位", "姓名", "名次", "比賽成績"}
    
    tables = soup.find_all("table")
    results_table = None
    headers = []
    
    for table in tables:
        rows = table.find_all("tr")
        if not rows:
            continue
            
        # Check first row
        first_row = rows[0]
        cells = [c.get_text(strip=True) for c in first_row.find_all(["td", "th"])]
        
        # Ensure it's not a container table by checking cell count
        if len(cells) > 20:
            continue

        if target_headers_set.issubset(set(cells)):
            results_table = table
            headers = cells
            break
            
    if not results_table:
        return None

    rows = []
    
    # Process data rows
    # We already have headers from the loop
    
    for tr in results_table.find_all("tr")[1:]:  # Skip header
        cells = tr.find_all(["td", "th"])
        if len(cells) != len(headers):
            continue
            
        row_data = []
        for i, cell in enumerate(cells):
            # Special handling for '姓名' column which might have hidden input
            if headers[i] == "姓名":
                # Remove inputs from cell before getting text
                # We work on a copy or extract text directly excluding input values
                # But actually, get_text() includes input values if they are rendered? 
                # No, BeautifulSoup .get_text() gets node text content. 
                # <input value="Hidden"> Name -> " Name"
                # But we should be careful if input is inside.
                # Let's just strip text. The hidden input separates text nodes.
                
                # Check if there is an input tag
                if cell.find("input"):
                    # Get text only from direct children or navigable strings, ignoring tags
                    # Or just get all text, as input value attribute is not part of .text
                    cell_text = cell.get_text(separator=" ", strip=True)
                else:
                    cell_text = cell.get_text(separator=" ", strip=True)
            else:
                cell_text = cell.get_text(strip=True)
            
            row_data.append(cell_text)
            
        # Skip empty rows (sometimes used for spacing)
        if all(not d for d in row_data):
            continue
            
        rows.append(row_data)

    if not rows:
        return None
        

    return pd.DataFrame(rows, columns=headers)


def fetch_all_results(
    handler: TSAAPIHandler,
    competition_id: str,
    competition_name: str,
    verbose: bool = True
) -> pd.DataFrame:
    """
    Fetch all results for a competition across all events.

    Args:
        handler: TSAAPIHandler instance
        competition_id: Competition ID to fetch
        competition_name: Competition name for labeling
        verbose: Print progress messages

    Returns:
        Combined DataFrame with all results
    """
    all_results = []
    summary = {
        "total_events": 0,
        "total_results": 0,
        "empty_events": 0,
    }

    # Get all events for this competition
    if verbose:
        print(f"Fetching events for competition: {competition_name}")
    
    events = handler.get_events(competition_id)
    summary["total_events"] = len(events)

    if verbose:
        print(f"Found {len(events)} events")

    if not events:
        if verbose:
            print(f"Warning: No events found for competition {competition_id}")
        return pd.DataFrame()

    # Create a dummy competition object for data binding
    comp_obj = Competition(id=competition_id, name=competition_name)

    for i, event in enumerate(events):
        if verbose and (i % 5 == 0 or i == len(events) - 1):
            # Print progress every 5 events
            print(f"  Processing event {i+1}/{len(events)}: {event.level_name} - {event.name}")

        # Fetch results
        # Note: We rely on TSAAPIHandler.get_results to handle the standardization
        try:
            results_df = handler.get_results(comp_obj, event)

            if results_df is None or results_df.empty:
                summary["empty_events"] += 1
                continue

            all_results.append(results_df)
            summary["total_results"] += len(results_df)

        except Exception as e:
            print(f"    Error fetching event {event.name}: {e}")
            continue

    if verbose:
        print(f"\nSummary:")
        print(f"  Events processed: {summary['total_events']}")
        print(f"  Events with no results: {summary['empty_events']}")
        print(f"  Total result rows: {summary['total_results']}")

    if not all_results:
        return pd.DataFrame()

    # Combine all results
    combined_df = pd.concat(all_results, ignore_index=True)

    return combined_df
