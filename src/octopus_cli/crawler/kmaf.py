"""crawler.kmaf

Kaohsiung Municipal Athletics Federation (KMAF) Competition Data Crawler
Target URL: http://kcc.nowforyou.com/register/gameeventqry.asp

This module provides typed interfaces for crawling swimming competition data from
the KMAF score query system.

It mirrors the architecture of the KCSAT crawler:
- Typed dataclasses for competitions, levels, events, and results
- Session-based API handlers (built on SessionAPIHandler)
- Parsers for HTML select options and result tables
- DataFrame conversion utilities matching existing CSV schema
"""

from dataclasses import dataclass
from typing import List, Optional
from bs4 import BeautifulSoup
import pandas as pd

from .time import df_standardize_time_record
from .session_api import SessionAPIHandler


# KMAF specific configuration
KMAF_BASE_URL = "http://kcc.nowforyou.com"
KMAF_QUERY_URL = f"{KMAF_BASE_URL}/register/gameeventqry.asp"


@dataclass
class Competition:
    """Represents a swimming competition"""
    id: str
    name: str


@dataclass
class Level:
    """Represents a competition level/age group (組別)"""
    id: str
    name: str


@dataclass
class Event:
    """Represents a swimming event (項目)"""
    id: str
    name: str


@dataclass
class Query:
    """Query parameters for fetching results"""
    competition_id: str
    level_id: str
    event_id: str
    pre_or_final: str = "2"  # 1=Pre, 2=Final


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


class KMAFAPIHandler(SessionAPIHandler):
    """
    API handler for KMAF swimming competition data.
    
    The site uses ASP session cookies and form POSTs to maintain state.
    """

    def __init__(self, cache_dir: Optional[str] = None):
        """Initialize the KMAF API handler."""
        super().__init__(base_url=KMAF_BASE_URL, init_url=KMAF_QUERY_URL, cache_dir=cache_dir)
        # Default encoding for this site (often Big5 or UTF-8, usually requests detects it, 
        # but we can enforce if needed. Let's rely on auto-detection first, or force utf-8 if fixtures suggest it)

    def get_competitions(self) -> List[Competition]:
        """
        Fetch list of all available competitions.
        Initializes session by fetching the main page.
        """
        html = self.fetch_html(KMAF_QUERY_URL)
        competitions = parse_competitions_from_html(html)
        
        if not competitions:
            raise ValueError("No competitions found on query page")
            
        return competitions

    def get_levels(self, competition_id: str) -> List[Level]:
        """
        Fetch levels for a competition.
        Requires POSTing competition_id which refreshes the page with level options.
        """
        # ASP sites often need existing state or just the right params. 
        # Here we mimic the simple flow: POST xgameno -> get page with levels populated.
        form_data = {
            "xgameno": competition_id
        }
        # We use post_form_html to get the page content
        html = self.post_form_html(KMAF_QUERY_URL, data=form_data)
        
        return parse_levels_from_html(html)

    def get_events(self, competition_id: str, level_id: str) -> List[Event]:
        """
        Fetch events for a competition and level.
        Requires POSTing competition_id AND level_id.
        """
        form_data = {
            "xgameno": competition_id,
            "xclassno": level_id
        }
        html = self.post_form_html(KMAF_QUERY_URL, data=form_data)
        
        return parse_events_from_html(html)

    def get_results(self, query: Query) -> Optional[pd.DataFrame]:
        """
        Fetch results for a specific competition/level/event.
        """
        form_data = {
            "xgameno": query.competition_id,
            "xclassno": query.level_id,
            "xplayno": query.event_id,
            "xpre": query.pre_or_final,
            "xorderkey": "3",  # 3=Rank (名次), 1=Index (項次), 2=Unit (單位)
            "xgameevent": "查詢" # Required action trigger
        }
        
        html = self.post_form_html(KMAF_QUERY_URL, data=form_data)
        
        if not html:
            return None
            
        return parse_results_table(html)


def parse_competitions_from_html(html: str) -> List[Competition]:
    """Parse competition list from 'xgameno' select."""
    return _parse_select_options(html, "xgameno", Competition)


def parse_levels_from_html(html: str) -> List[Level]:
    """Parse level list from 'xclassno' select."""
    return _parse_select_options(html, "xclassno", Level)


def parse_events_from_html(html: str) -> List[Event]:
    """Parse event list from 'xplayno' select."""
    events = _parse_select_options(html, "xplayno", Event)
    # Filter out statistics/aggregate options which are not actual race events
    return [
        e for e in events 
        if "積分統計" not in e.name and "獎牌統計" not in e.name
    ]


def _parse_select_options(html: str, select_name: str, dataclass_type):
    """Helper to parse options from a specific select element."""
    if not html:
        return []
        
    soup = BeautifulSoup(html, "html.parser")
    select = soup.find("select", {"name": select_name})
    
    if not select:
        return []
        
    items = []
    for option in select.find_all("option"):
        value = (option.get("value") or "").strip()
        text = option.get_text(strip=True)
        
        # Skip empty/default placeholders if they have empty value
        if not value:
            continue
            
        items.append(dataclass_type(id=value, name=text))
        
    return items


def parse_results_table(html: str) -> Optional[pd.DataFrame]:
    """
    Parse results from the 'data1' class table.
    
    Expected columns in raw HTML:
    名次, 項目, 單位, 選手, 比賽成績, 備註, ＊
    """
    if not html:
        return None

    soup = BeautifulSoup(html, "html.parser")
    
    # KMAF pages often have multiple 'data1' tables (search form + results)
    # We iterate through them to find the real results table.
    candidate_tables = soup.find_all("table", {"class": "data1"})
    
    # If no data1 table, try fallback search
    if not candidate_tables:
        for t in soup.find_all("table"):
            if "名次" in t.get_text():
                candidate_tables.append(t)
                
    if not candidate_tables:
        return None

    for table in candidate_tables:
        rows = []
        headers = []
        
        trs = table.find_all("tr")
        header_tr_index = -1
        
        # Scan for header row
        for i, tr in enumerate(trs):
            cells = [c.get_text(strip=True) for c in tr.find_all(["th", "td"])]
            
            # Header must have "名次" AND be a proper row with multiple columns
            # (The search form is also data1 but usually 1 cell with colspan)
            if "名次" in cells and len(cells) > 3:
                header_tr_index = i
                headers = cells
                break
                
        if header_tr_index == -1:
            continue  # This table is not the results table
            
        # We found the header in this table, now parse it
        # Extract data rows starting after the header
        for tr in trs[header_tr_index + 1:]:
            cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
            
            if not cells:
                continue
                
            if len(cells) == len(headers):
                rows.append(cells)
            elif len(cells) > 0:
                pass
                
        if rows:
            return pd.DataFrame(rows, columns=headers)

    return None


def kmaf_convert_to_standard_schema(
    df: pd.DataFrame,
    level_name: str,
    event_name: str,
    competition_name: str
) -> pd.DataFrame:
    """
    Convert KMAF result DataFrame to standard CSV schema.
    
    Raw columns: [名次, 項目, 單位, 選手, 比賽成績, 備註, ＊]
    Target columns: [名次, 歲級, 項目, 姓名, 單位名稱, 比賽成績, 備註, 賽事]
    """
    # 1. Map columns
    column_mapping = {
        "名次": "名次",
        "選手": "姓名",
        "單位": "單位名稱",
        "比賽成績": "比賽成績",
        "備註": "備註"
    }
    
    df = df.rename(columns=column_mapping)
    
    # 2. Add contexts
    if "歲級" not in df.columns:
        df["歲級"] = level_name
        
    if "賽事" not in df.columns:
        df["賽事"] = competition_name

    # 3. Handle '項目' (Event)
    # The raw '項目' column often contains redundant info. 
    # Validating if we should use the passed `event_name` or the raw column.
    # Usually standard schema prefers the canonical event name passed from the crawler loop.
    # But let's check if '項目' exists in df (renamed or original).
    # KMAF raw has '項目'.
    
    # Overwrite '項目' with the cleaner event_name from selection context,
    # or keep raw if that's preferred. The spec says "Derived from Current Event Context or parsed from 項目 column".
    # Existing kcsat parser prefers the passed `event_name` (cleaned).
    # Let's clean the passed `event_name` similarly to kcsat (remove suffixes if any, though KMAF seems simpler).
    df["項目"] = event_name
    
    # 4. Ensure all standard columns exist
    if "備註" not in df.columns:
        df["備註"] = ""
        
    # 5. Select and Order columns
    standard_columns = ["名次", "歲級", "項目", "姓名", "單位名稱", "比賽成績", "備註", "賽事"]
    
    # Filter to only available columns (fail-safe) then reindex
    available_cols = [c for c in standard_columns if c in df.columns]
    df = df[available_cols]
    
    # Reindex to force order and add missing columns as empty
    df = df.reindex(columns=standard_columns, fill_value="")
    
    # 6. Standardize time
    if "比賽成績" in df.columns:
        df = df_standardize_time_record(df, column_name="比賽成績")
        
    # 7. Sort by Rank (名次) explicitly
    # Convert to numeric for sorting, pushing non-numerics to end
    if "名次" in df.columns:
        # Create temporary numeric rank column
        df["_rank_num"] = pd.to_numeric(df["名次"], errors="coerce")
        # Sort by numeric rank, putting NaNs (failed conversions) at the end
        df = df.sort_values(by="_rank_num", na_position="last")
        # Drop temporary column
        df = df.drop(columns=["_rank_num"])
        
    return df


def fetch_all_results(
    handler: KMAFAPIHandler,
    competition_id: str,
    competition_name: str,
    verbose: bool = True
) -> pd.DataFrame:
    """
    Fetch all results for a competition across all levels and events.

    Args:
        handler: KMAFAPIHandler instance
        competition_id: Competition ID to fetch
        competition_name: Competition name for labeling
        verbose: Print progress messages

    Returns:
        Combined DataFrame with all results
    """
    all_results = []
    summary = {
        "total_levels": 0,
        "total_events": 0,
        "total_results": 0,
        "empty_events": 0,
    }

    # Get all levels for this competition
    levels = handler.get_levels(competition_id)
    summary["total_levels"] = len(levels)

    if verbose:
        print(f"Found {len(levels)} levels for competition {competition_name}")

    if not levels:
        if verbose:
            print(f"Warning: No levels found for competition {competition_id}")
        return pd.DataFrame()

    for level in levels:
        if verbose:
            print(f"  Processing level: {level.name}")

        # Get all events for this level
        events = handler.get_events(competition_id, level.id)
        summary["total_events"] += len(events)

        if not events:
            if verbose:
                print(f"    Warning: No events found for level {level.name}")
            continue

        for event in events:
            if verbose:
                print(f"    Fetching event: {event.name}")

            # Fetch results
            query = Query(
                competition_id=competition_id,
                level_id=level.id,
                event_id=event.id
            )

            results_df = handler.get_results(query)

            if results_df is None or results_df.empty:
                summary["empty_events"] += 1
                if verbose:
                    print(f"      No results found")
                continue

            # Convert to standard schema
            standardized_df = kmaf_convert_to_standard_schema(
                results_df,
                level_name=level.name,
                event_name=event.name,
                competition_name=competition_name
            )

            all_results.append(standardized_df)
            summary["total_results"] += len(standardized_df)

            if verbose:
                print(f"      Fetched {len(standardized_df)} results")

    if verbose:
        print(f"\nSummary:")
        print(f"  Levels processed: {summary['total_levels']}")
        print(f"  Events processed: {summary['total_events']}")
        print(f"  Events with no results: {summary['empty_events']}")
        print(f"  Total result rows: {summary['total_results']}")

    if not all_results:
        return pd.DataFrame()

    # Combine all results
    combined_df = pd.concat(all_results, ignore_index=True)

    return combined_df

__all__ = [
    'Competition',
    'Level',
    'Event',
    'Query',
    'ResultRow',
    'KMAFAPIHandler',
    'KMAF_BASE_URL',
    'parse_competitions_from_html',
    'parse_levels_from_html',
    'parse_events_from_html',
    'parse_results_table',
    'kmaf_convert_to_standard_schema',
    'fetch_all_results',
]
