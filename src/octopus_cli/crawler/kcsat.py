"""crawler.kcsat

KCSAT-family Competition Data Crawler

This module provides typed interfaces for crawling swimming competition data from
KCSAT-family score search sites, including:

- Kaohsiung Water Sports Development Association: https://swim.kcsat.org
- Dream Sports School (夢想體育學校): https://swim4.kcsat.org
- Taichung School Sports: https://swim6.kcsat.org
- Kaohsiung School Sports: https://swim7.kcsat.org
- Taichung Swimming Association: https://swim8.kcsat.org

It mirrors the overall architecture used by other crawlers in this repo and
provides:

- Typed dataclasses for competitions, levels, events, and results
- Session-based API handlers (built on SessionAPIHandler)
- Parsers for HTML select options and result tables
- DataFrame conversion utilities matching existing CSV schema
"""

from dataclasses import dataclass
import re
from typing import List, Optional
from bs4 import BeautifulSoup
import pandas as pd

import json
import os
from pathlib import Path
from datetime import datetime
from .time import convert_time_format, df_standardize_time_record
from .session_api import SessionAPIHandler
from octopus_cli.tool.path_safety import safe_output_path, sanitize_filename
from octopus_cli.tool.schema import safe_to_csv, standardize_result_df


# Known KCSAT-family endpoints
KCSAT_KAOHSIUNG_BASE_URL = "https://swim.kcsat.org"
KCSAT_DREAM_SPORTS_SCHOOL_BASE_URL = "https://swim4.kcsat.org"
KCSAT_TAICHUNG_SCHOOL_SPORTS_BASE_URL = "https://swim6.kcsat.org"
KCSAT_KAOHSIUNG_SCHOOL_SPORTS_BASE_URL = "https://swim7.kcsat.org"
KCSAT_TAICHUNG_BASE_URL = "https://swim8.kcsat.org"


# Export public API
__all__ = [
    'SessionAPIHandler',
    'KCSAT_TAICHUNG_BASE_URL',
    'KCSAT_KAOHSIUNG_BASE_URL',
    'KCSAT_DREAM_SPORTS_SCHOOL_BASE_URL',
    'KCSAT_TAICHUNG_SCHOOL_SPORTS_BASE_URL',
    'KCSAT_KAOHSIUNG_SCHOOL_SPORTS_BASE_URL',
    'Competition',
    'Level',
    'Event',
    'Query',
    'ResultRow',
    'KCSATAPIHandler',
    'KCSATTaichungAPIHandler',
    'KCSATKaohsiungAPIHandler',
    'KCSATDreamSportsSchoolAPIHandler',
    'KCSATTaichungSchoolSportsAPIHandler',
    'KCSATKaohsiungSchoolSportsAPIHandler',
    'parse_site_title_from_html',
    'parse_site_name_from_html',
    'parse_competitions_from_html',
    'parse_levels_from_select',
    'parse_events_from_select',
    'parse_results_from_html',
    'parse_results_table',
    'kcsat_convert_to_standard_schema',
    'fetch_all_results',
    'download_meet_to_origin',
    'combine_from_origin',
]


@dataclass
class Competition:
    """Represents a swimming competition"""
    id: str
    name: str


@dataclass
class Level:
    """Represents a competition level/age group (級別)"""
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
    ipc_group_id: Optional[str] = None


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


class KCSATAPIHandler(SessionAPIHandler):
    """
    API handler for KCSAT swimming competition data.

    Inherits from SessionAPIHandler for session management and cookie propagation.
    Provides methods for fetching competitions, levels, events, and results.
    """

    def __init__(self, base_url: str, cache_dir: Optional[str] = None, request_delay: float = 0.15):
        """Initialize the KCSAT-family API handler.

        Args:
            base_url: Site base URL, e.g. "https://swim8.kcsat.org" or "https://swim.kcsat.org".
            cache_dir: Optional cache directory for storing API responses.
                If None, caching is disabled.
            request_delay: Minimum delay in seconds between live HTTP requests.
        """
        normalized_base_url = base_url.rstrip("/")
        init_url = f"{normalized_base_url}/score_search"
        super().__init__(
            base_url=normalized_base_url,
            init_url=init_url,
            cache_dir=cache_dir,
            request_delay=request_delay,
        )

    def get_competitions(self) -> List[Competition]:
        """
        Fetch list of all available competitions.

        This also initializes the session by fetching the score_search page,
        which establishes the ci_session cookie needed for subsequent API calls.

        Returns:
            List of Competition objects

        Raises:
            ValueError: If no competitions are found
        """
        # Fetch HTML using base class method (also initializes session)
        html = self.fetch_html(f"{self.base_url}/score_search")

        # Parse competitions from HTML
        competitions = parse_competitions_from_html(html)

        if not competitions:
            raise ValueError("No competitions found on score search page")

        return competitions

    def get_levels(self, competition_id: str, ipc_group_id: Optional[str] = None) -> List[Level]:
        """
        Fetch levels (age groups) for a competition.

        Args:
            competition_id: Competition ID
            ipc_group_id: Optional IPC group ID

        Returns:
            List of Level objects
        """
        url = f"{self.base_url}/game/get_game_level"

        # Build form data
        form_data = {'i': competition_id}
        if ipc_group_id:
            form_data['ipc_g'] = ipc_group_id

        # POST form data to get levels
        data = self.post_form(url, data=form_data)

        if not data.get("result"):
            return []

        return parse_levels_from_select(data.get("select", ""))

    def get_events(self, competition_id: str, level_id: str, ipc_group_id: Optional[str] = None) -> List[Event]:
        """
        Fetch events for a competition and level.

        Args:
            competition_id: Competition ID
            level_id: Level ID (passed as 'ei' parameter to API)
            ipc_group_id: Optional IPC group ID

        Returns:
            List of Event objects
        """
        url = f"{self.base_url}/game/get_game_event"

        # Build form data (level_id is passed as 'ei')
        form_data = {'i': competition_id, 'ei': level_id}
        if ipc_group_id:
            form_data['ipc_g'] = ipc_group_id

        # POST form data to get events
        data = self.post_form(url, data=form_data)

        if not data.get("result"):
            return []

        return parse_events_from_select(data.get("select", ""))

    def get_results(self, query: Query) -> Optional[pd.DataFrame]:
        """
        Fetch results for a specific competition/level/event combination.

        Uses POST method and parses HTML response containing two tables:
        1. Event metadata table
        2. Competition results table with columns: [名次, 比賽成績, 運動員, 泳隊名稱, 備註]

        Args:
            query: Query object with competition_id, level_id, event_id

        Returns:
            DataFrame with results or None if no results found
        """
        url = f"{self.base_url}/game/get_search_result"

        # Build form data
        form_data = {
            'i': query.competition_id,
            'li': query.level_id,
            'ei': query.event_id
        }
        if query.ipc_group_id:
            form_data['ipc_g'] = query.ipc_group_id

        # POST form data to get HTML response
        html_response = self.post_form_html(url, data=form_data)

        if not html_response or html_response.strip() == "":
            return None

        # Parse HTML to extract the results table (second table)
        return parse_results_from_html(html_response)

class KCSATTaichungAPIHandler(KCSATAPIHandler):
    """Convenience handler for Taichung (swim8.kcsat.org)."""

    def __init__(self, cache_dir: Optional[str] = None):
        super().__init__(base_url=KCSAT_TAICHUNG_BASE_URL, cache_dir=cache_dir)


class KCSATKaohsiungAPIHandler(KCSATAPIHandler):
    """Convenience handler for Kaohsiung (swim.kcsat.org)."""

    def __init__(self, cache_dir: Optional[str] = None):
        super().__init__(base_url=KCSAT_KAOHSIUNG_BASE_URL, cache_dir=cache_dir)


class KCSATDreamSportsSchoolAPIHandler(KCSATAPIHandler):
    """KCSAT-family handler for https://swim4.kcsat.org (夢想體育學校)."""

    def __init__(self, cache_dir: Optional[str] = None):
        super().__init__(base_url=KCSAT_DREAM_SPORTS_SCHOOL_BASE_URL, cache_dir=cache_dir)


class KCSATTaichungSchoolSportsAPIHandler(KCSATAPIHandler):
    """KCSAT-family handler for https://swim6.kcsat.org (Taichung School Sports)."""

    def __init__(self, cache_dir: Optional[str] = None):
        super().__init__(base_url=KCSAT_TAICHUNG_SCHOOL_SPORTS_BASE_URL, cache_dir=cache_dir)


class KCSATKaohsiungSchoolSportsAPIHandler(KCSATAPIHandler):
    """KCSAT-family handler for https://swim7.kcsat.org (Kaohsiung School Sports)."""

    def __init__(self, cache_dir: Optional[str] = None):
        super().__init__(base_url=KCSAT_KAOHSIUNG_SCHOOL_SPORTS_BASE_URL, cache_dir=cache_dir)


def parse_site_title_from_html(html: str) -> Optional[str]:
    """Parse the site title (organization/meet label) from the score_search HTML.

    The KCSAT-family sites typically include the organizer name in the <title> tag.
    This helper keeps naming decisions grounded in the page content and is useful
    for fixture validation.
    """
    if not html or html.strip() == "":
        return None

    soup = BeautifulSoup(html, "html.parser")
    title_tag = soup.find("title")
    if not title_tag:
        return None

    title = title_tag.get_text(strip=True)
    return title or None


def parse_site_name_from_html(html: str) -> Optional[str]:
    """Parse a stable, human-facing site name from the score_search HTML.

    For KCSAT-family sites, the <title>/<span class='sitename'> can be an org name
    (e.g. a specific school). For "school sports" instances, a clearer label is
    usually present in the competitions dropdown options (e.g. "高雄市中等學校運動會").

    Strategy:
    1) Prefer the first non-zero competition option text, with year/prefix stripped.
    2) Fallback to the HTML <title>.
    """
    if not html or html.strip() == "":
        return None

    soup = BeautifulSoup(html, "html.parser")

    select = soup.find("select", {"name": "search_game_filter"})
    if select:
        for option in select.find_all("option"):
            value = (option.get("value") or "").strip()
            if not value or value == "0":
                continue

            name = option.get_text(strip=True)
            # Strip leading year-like prefixes: "114年", "114學年度"...
            name = re.sub(r"^\d{2,4}(年|學年度|學年|年度)", "", name)
            # Strip common swim-specific suffixes.
            name = name.replace("游泳比賽", "")
            name = name.replace("(游泳項目)", "")
            name = name.replace("（游泳項目）", "")
            return name.strip() or None

    return parse_site_title_from_html(html)

def parse_competitions_from_html(html: str) -> List[Competition]:
    """
    Parse competition list from HTML page.

    Args:
        html: HTML content from score_search page

    Returns:
        List of Competition objects
    """
    soup = BeautifulSoup(html, "html.parser")
    competitions = []

    # Find the competition select dropdown
    select = soup.find("select", {"name": "search_game_filter"})
    if not select:
        return []

    for option in select.find_all("option"):
        value = option.get("value", "0")
        if value == "0":
            continue

        name = option.text.strip()
        competitions.append(Competition(id=value, name=name))

    return competitions


def parse_levels_from_select(html: str) -> List[Level]:
    """
    Parse level options from HTML select element.

    Args:
        html: HTML select element as string

    Returns:
        List of Level objects
    """
    soup = BeautifulSoup(html, "html.parser")
    levels = []

    for option in soup.find_all("option"):
        value = option.get("value", "0")
        if value == "0":
            continue

        name = option.text.strip()
        levels.append(Level(id=value, name=name))

    return levels


def parse_events_from_select(html: str) -> List[Event]:
    """
    Parse event options from HTML select element.

    Args:
        html: HTML select element as string

    Returns:
        List of Event objects
    """
    soup = BeautifulSoup(html, "html.parser")
    events = []

    for option in soup.find_all("option"):
        value = option.get("value", "0")
        if value == "0":
            continue

        name = option.text.strip()
        events.append(Event(id=value, name=name))

    return events


def parse_results_from_html(html: str) -> Optional[pd.DataFrame]:
    """
    Parse results from HTML response containing multiple tables.

    The HTML response contains two tables:
    1. Event metadata table
    2. Competition results table with columns: [名次, 比賽成績, 運動員, 泳隊名稱, 備註]

    Args:
        html: Full HTML response content

    Returns:
        DataFrame with parsed results from the second table, or None if parsing fails
    """
    if not html or html.strip() == "":
        return None

    soup = BeautifulSoup(html, "html.parser")
    tables = soup.find_all("table")

    # We need at least 2 tables (metadata and results)
    if len(tables) < 2:
        return None

    # The second table contains the competition results
    results_table = tables[1]

    # Extract table data
    rows: list[list[str]] = []
    for tr in results_table.find_all("tr"):
        cells = [cell.get_text(strip=True) for cell in tr.find_all(["td", "th"])]
        if not cells:
            continue
        # Some pages contain placeholder/empty rows like: <tr><td></td></tr>
        # Those break DataFrame construction because the header has 5 columns.
        if all(c == "" for c in cells):
            continue
        rows.append(cells)

    if not rows or len(rows) < 2:
        return None

    header = rows[0]
    header_len = len(header)

    # Keep only rows that match the header width.
    data_rows = [r for r in rows[1:] if len(r) == header_len]
    if not data_rows:
        return None

    try:
        return pd.DataFrame(data_rows, columns=header)
    except ValueError:
        # As a last resort, pad/truncate rows to the header length.
        normalized = [(r + [""] * header_len)[:header_len] for r in data_rows]
        return pd.DataFrame(normalized, columns=header)


def parse_results_table(html: str) -> Optional[pd.DataFrame]:
    """
    Parse results table from HTML table element.

    This is used for parsing single table HTML (legacy/test fixtures).

    Args:
        html: HTML table content

    Returns:
        DataFrame with parsed results or None if parsing fails
    """
    if not html or html.strip() == "":
        return None

    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")

    if not table:
        return None

    # Extract table data
    rows: list[list[str]] = []
    for tr in table.find_all("tr"):
        cells = [cell.get_text(strip=True) for cell in tr.find_all(["td", "th"])]
        if not cells:
            continue
        if all(c == "" for c in cells):
            continue
        rows.append(cells)

    if not rows or len(rows) < 2:
        return None

    header = rows[0]
    header_len = len(header)
    data_rows = [r for r in rows[1:] if len(r) == header_len]
    if not data_rows:
        return None

    try:
        return pd.DataFrame(data_rows, columns=header)
    except ValueError:
        normalized = [(r + [""] * header_len)[:header_len] for r in data_rows]
        return pd.DataFrame(normalized, columns=header)


def kcsat_convert_to_standard_schema(
    df: pd.DataFrame,
    level_name: str,
    event_name: str,
    meet_name: str
) -> pd.DataFrame:
    """
    Convert KCSAT result DataFrame to standard CSV schema.

    Matches the schema used in existing CSV files:
    名次, 歲級, 項目, 姓名, 單位名稱, 比賽成績, 備註, 賽事

    Args:
        df: Input DataFrame from KCSAT
        level_name: Level/age group name (will be formatted to remove spaces)
        event_name: Event name (includes suffixes like "-計時決賽")
        meet_name: Meet (competition) name

    Returns:
        DataFrame with standardized columns
    """
    # Format level_name: remove all spaces
    # Example: "國小 中年級 女子組" -> "國小中年級女子組"
    level_name = level_name.replace(" ", "").replace("\u3000", "")  # Remove both regular space and full-width space

    # Format event_name: remove everything after and including "-"
    # Example: "50公尺自由式-計時決賽" -> "50公尺自由式"
    # if "-" in event_name:
    #     event_name = event_name.split("-")[0].strip()

    # Map KCSAT columns to standard schema
    # KCSAT table columns: [名次, 比賽成績, 運動員, 泳隊名稱, 備註]
    # Standard schema: [名次, 歲級, 項目, 姓名, 單位名稱, 比賽成績, 備註, 賽事]
    column_mapping = {
        "名次": "名次",
        "比賽成績": "比賽成績",
        "運動員": "姓名",          # KCSAT uses 運動員
        "泳隊名稱": "單位名稱",    # KCSAT uses 泳隊名稱
        "備註": "備註",
    }

    # Rename columns if they exist
    for old_col, new_col in column_mapping.items():
        if old_col in df.columns:
            df = df.rename(columns={old_col: new_col})

    # Add required columns
    if "歲級" not in df.columns:
        df["歲級"] = level_name

    if "項目" not in df.columns:
        df["項目"] = event_name

    if "賽事" not in df.columns:
        df["賽事"] = meet_name

    if "備註" not in df.columns:
        df["備註"] = ""

    # Parse event type (賽制) from event name (項目) if not explicitly present
    # Case 1: 項目 contains suffix like "-預賽", "-決賽", "-計時決賽"
    if "賽制" not in df.columns and not df.empty and "項目" in df.columns:
        # Assume all rows in this batch have the same event name (this function is per-event)
        event_val = str(df["項目"].iloc[0])
        suffix_map = {
            "-預賽": "預賽",
            "-決賽": "決賽",
            "-計時決賽": "計時決賽"
        }
        
        found = False
        for suffix, type_name in suffix_map.items():
            if suffix in event_val:
                df["賽制"] = type_name
                # Remove suffix from 項目
                df["項目"] = df["項目"].astype(str).str.replace(suffix, "", regex=False)
                found = True
                break
        
        if not found:
             df["賽制"] = "" # Default to empty if no known suffix found
    elif "賽制" not in df.columns:
        df["賽制"] = ""

    # Normalize special freestyle distance events (800m, 1500m)
    # KCSAT sometimes labels them just as "800公尺" or "1500公尺"
    # We want "800公尺自由式", "1500公尺自由式"
    if "項目" in df.columns and not df.empty:
         # Check singular event_val again (since logic is per event)
        current_event = str(df["項目"].iloc[0])
        if current_event in ["800公尺", "1500公尺"]:
            df["項目"] = current_event + "自由式"

    return standardize_result_df(df, normalize_time=True)


def fetch_all_results(
    handler: KCSATAPIHandler,
    meet_id: str,
    meet_name: str,
    verbose: bool = True
) -> pd.DataFrame:
    """
    Fetch all results for a meet (competition) across all levels and events.

    Args:
        handler: KCSATAPIHandler instance
        meet_id: Meet ID to fetch
        meet_name: Meet name for labeling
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

    # Get all levels for this meet
    levels = handler.get_levels(meet_id)
    summary["total_levels"] = len(levels)

    if verbose:
        print(f"Found {len(levels)} levels for meet {meet_name}")

    if not levels:
        if verbose:
            print(f"Warning: No levels found for meet {meet_id}")
        return pd.DataFrame()

    for level in levels:
        if verbose:
            print(f"  Processing level: {level.name}")

        # Get all events for this level
        events = handler.get_events(meet_id, level.id)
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
                competition_id=meet_id,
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
            standardized_df = kcsat_convert_to_standard_schema(
                results_df,
                level_name=level.name,
                event_name=event.name,
                meet_name=meet_name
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


def download_meet_to_origin(
    handler: KCSATAPIHandler,
    meet: Competition,
    output_dir: Path,
    level_filter: Optional[str] = None,
    event_filter: Optional[str] = None,
    verbose: bool = True
) -> Path:
    """
    Download meet data to filesystem in standardized origin format.

    Structure:
    {output_dir}/{meet_name}_{meet_id}/
        {level_name}_{level_id}/
            {event_name}_{event_id}/
                metadata.json
                results.csv

    Args:
        handler: KCSATAPIHandler instance
        meet: Competition (meet) object to download
        output_dir: Root directory for origin data
        level_filter: Optional level ID to filter by
        event_filter: Optional event ID to filter by
        verbose: Print progress messages
    """
    # Create meet directory
    safe_meet_name = sanitize_filename(meet.name, fallback="meet", strip_dirs=True)
    safe_meet_id = sanitize_filename(str(meet.id), fallback="id", strip_dirs=True)
    meet_dir = safe_output_path(output_dir, f"{safe_meet_name}_{safe_meet_id}", fallback=f"meet_{safe_meet_id}")
    meet_dir.mkdir(parents=True, exist_ok=True)

    if verbose:
        print(f"Downloading meet {meet.name} to {meet_dir}")

    levels = handler.get_levels(meet.id)
    if verbose:
        print(f"Found {len(levels)} levels")

    for level in levels:
        if level_filter and level.id != level_filter:
            continue

        if verbose:
            print(f"  Processing level: {level.name}")

        safe_level_name = sanitize_filename(level.name, fallback="level", strip_dirs=True)
        safe_level_id = sanitize_filename(str(level.id), fallback="id", strip_dirs=True)
        level_dir = safe_output_path(meet_dir, f"{safe_level_name}_{safe_level_id}", fallback=f"level_{safe_level_id}")
        level_dir.mkdir(exist_ok=True)

        events = handler.get_events(meet.id, level.id)
        if not events:
            continue

        for event in events:
            if event_filter and event.id != event_filter:
                continue

            if verbose:
                print(f"    Fetching event: {event.name}")

            safe_event_name = sanitize_filename(event.name, fallback="event", strip_dirs=True)
            safe_event_id = sanitize_filename(str(event.id), fallback="id", strip_dirs=True)
            event_dir = safe_output_path(
                level_dir,
                f"{safe_event_name}_{safe_event_id}",
                fallback=f"event_{safe_event_id}",
            )
            event_dir.mkdir(exist_ok=True)

            # Check if already exists (optional optimization, but we overwrite for now to be fresh)
            
            query = Query(
                competition_id=meet.id,
                level_id=level.id,
                event_id=event.id
            )

            # Get raw HTML/Text response to save as is? 
            # The spec says "results.csv" containing the raw table. 
            # So we should parse the table but NOT normalize it.
            # We can use handler.get_results which returns a DataFrame (raw table columns), 
            # or we need a new method to get raw HTML. 
            # handler.get_results calls parse_results_from_html.
            # parse_results_from_html returns a DataFrame with columns like [名次, 比賽成績, 運動員, 泳隊名稱, 備註].
            # This matches the spec requirement: "The data from the results table, **as-is** from the HTML... without normalization".
            
            results_df = handler.get_results(query)

            if results_df is None or results_df.empty:
                if verbose:
                    print(f"      No results found")
                continue

            # Save results.csv
            results_csv_path = event_dir / "results.csv"
            safe_to_csv(results_df, results_csv_path, index=False, encoding="utf-8")

            # Save metadata.json
            metadata = {
                "meet": {
                    "id": meet.id,
                    "name": meet.name
                },
                "competition": { # Keep for backward compatibility if needed, but 'meet' is preferred
                    "id": meet.id,
                    "name": meet.name
                },
                "level": {
                    "id": level.id,
                    "name": level.name
                },
                "event": {
                    "id": event.id,
                    "name": event.name
                },
                "url": f"{handler.base_url}/game/get_search_result",
                "crawled_at": datetime.now().isoformat()
            }
            
            metadata_path = event_dir / "metadata.json"
            metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    
    return meet_dir


def combine_from_origin(input_dir: Path) -> pd.DataFrame:
    """
    Combine results from origin directory into a single standardized DataFrame.

    Traverses the directory structure, reads metadata.json and results.csv,
    normalizes the data, and concatenates it.

    Args:
        input_dir: Root directory or meet directory to crawl

    Returns:
        Combined DataFrame
    """
    all_results = []

    # Walk through the directory tree
    for root, dirs, files in os.walk(input_dir):
        if "metadata.json" in files and "results.csv" in files:
            try:
                metadata_path = Path(root) / "metadata.json"
                results_path = Path(root) / "results.csv"

                metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
                results_df = pd.read_csv(results_path, encoding="utf-8")

                if results_df.empty:
                    continue

                # Extract context from metadata
                # Handle possible missing keys if metadata format changes, but assume spec compliance
                level_name = metadata.get("level", {}).get("name", "")
                event_name = metadata.get("event", {}).get("name", "")
                
                # Try 'meet' first, then 'competition'
                meet_data = metadata.get("meet", metadata.get("competition", {}))
                meet_name = meet_data.get("name", "")

                # Normalize
                standardized_df = kcsat_convert_to_standard_schema(
                    results_df,
                    level_name=level_name,
                    event_name=event_name,
                    meet_name=meet_name
                )

                all_results.append(standardized_df)

            except Exception as e:
                print(f"Error processing {root}: {e}")
                continue

    if not all_results:
        return pd.DataFrame()

    return pd.concat(all_results, ignore_index=True)
