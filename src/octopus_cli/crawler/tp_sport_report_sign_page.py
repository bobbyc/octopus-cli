"""
TP Sport Swimming Competition report sign Page Parser

This module provides object-oriented parsing of TP Sport (Taipei City Sports)
competition report sign HTML pages into structured data.

Example:
    >>> report = TPSportReportSignPage.from_file('report.html')
    >>> report.parse().to_csv('output.csv')

    >>> report = TPSportReportSignPage.from_url('https://...')
    >>> metadata = report.get_metadata()
    >>> df = report.get_dataframe()
"""

from dataclasses import dataclass, asdict
from typing import Optional, List
from pathlib import Path
import pandas as pd
from bs4 import BeautifulSoup
from io import StringIO
import re
import requests

from octopus_cli.tool.schema import safe_to_csv
from octopus_cli.tool.url_safety import validate_url

TP_SPORT_ALLOWED_HOSTS = ("sport-tp.utk.com.tw",)


@dataclass
class EventMetadata:
    """Represents swimming competition event metadata.

    Attributes:
        session: Event session number (場次)
        event_name: Swimming event type (項目)
        competition_time: Event date and time (比賽時間)
        participants_info: Participant count and ranking info (共X人取X名)
        group_info: Group number info (第 X / Y 組)
        record_meet: Meet record time (大會紀錄)
        record_standard: National standard time (全中運標準)
    """

    session: str = ""
    event_level: str = ""
    event_name: str = ""
    event_type: str = ""
    competition_time: Optional[str] = None
    participants_info: Optional[str] = None
    group_info: Optional[str] = None
    record_meet: Optional[str] = None
    record_standard: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return asdict(self)


@dataclass
class SwimmerResult:
    """Represents individual swimmer competition result.

    Attributes:
        check_in: Check-in status (檢錄)
        lane: Lane number (水道)
        group: Heat/group number (組別)
        team: School/club affiliation (單位)
        name: Swimmer name (姓名)
        time: Swimming time result (成績)
        rank: Final ranking (名次)
        notes: Additional notes/remarks (備註)
    """

    check_in: str
    lane: int
    group: str
    team: str
    name: str
    time: str
    rank: Optional[int] = None
    notes: str = ""

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return asdict(self)


class TPSportReportSignPage:
    """Parser for TP Sport swimming competition report sign HTML pages.

    This class parses TP Sport competition report sign pages and extracts structured data
    including event metadata and individual swimmer results.

    Attributes:
        html_content: Raw HTML content string
        soup: BeautifulSoup parsed HTML object
        metadata: Parsed event metadata
        results: List of parsed swimmer results

    Example:
        >>> report = TPSportReportSignPage.from_file('report.html')
        >>> report.parse()
        >>> df = report.get_dataframe()
        >>> report.to_csv('output.csv')

        >>> report = TPSportReportSignPage.from_url('https://...')
        >>> report.parse().to_csv('output.csv')
    """

    def __init__(self, html_content: str):
        """Initialize parser with HTML content.

        Args:
            html_content: Raw HTML string from TP Sport report sign page
        """
        self.html_content = html_content
        self.soup: Optional[BeautifulSoup] = None
        self.metadata_list: List[EventMetadata] = []
        self._df_results: Optional[pd.DataFrame] = None
        self._tables: List = []

    @classmethod
    def from_file(cls, file_path: str) -> "TPSportReportSignPage":
        """Factory method to create parser from HTML file.

        Args:
            file_path: Path to HTML file

        Returns:
            TPSportReportSignPage instance

        Example:
            >>> report = TPSportReportSignPage.from_file('report.html')
        """
        path = Path(file_path)
        with open(path, "r", encoding="utf-8") as f:
            html_content = f.read()
        return cls(html_content)

    @classmethod
    def from_url(cls, url: str, timeout: int = 30, encoding: str = "utf-8") -> "TPSportReportSignPage":
        """Factory method to create parser by fetching HTML from URL.

        Args:
            url: URL to TP Sport report sign page
            timeout: Request timeout in seconds (default: 30)
            encoding: HTML encoding (default: 'utf-8')

        Returns:
            TPSportReportSignPage instance

        Raises:
            requests.RequestException: If HTTP request fails
            requests.Timeout: If request times out

        Example:
            >>> url = 'https://...'
            >>> report = TPSportReportSignPage.from_url(url)
            >>> report.parse().to_csv('output.csv')
        """
        safe_url = validate_url(url, allowed_hosts=TP_SPORT_ALLOWED_HOSTS, allowed_schemes=("https",))
        response = requests.get(safe_url, timeout=timeout)
        response.raise_for_status()  # Raise exception for bad status codes
        response.encoding = encoding
        html_content = response.text
        return cls(html_content)

    def parse(self) -> "TPSportReportSignPage":
        """Parse HTML content and extract all data.

        This method orchestrates the parsing workflow:
        1. Parse HTML with BeautifulSoup
        2. Extract event metadata (may have multiple groups/heats)
        3. Extract swimmer results from all groups

        Returns:
            Self for method chaining

        Raises:
            ValueError: If HTML structure is invalid
        """
        self._parse_html()
        self._parse_all_groups()
        return self

    def _parse_html(self) -> None:
        """Parse HTML content with BeautifulSoup."""
        self.soup = BeautifulSoup(self.html_content, "lxml")

    def _parse_all_groups(self) -> None:
        """Parse all groups/heats in the document.

        TP Sport reports may contain multiple groups (組) for the same event.
        Each group has its own metadata table and results table.
        """
        # Find all metadata tables by looking for tables with "場次" text
        all_results = []

        # Find all divs with id="signtitle" which marks the beginning of each group
        signtitles = self.soup.find_all("div", id="signtitle")

        if not signtitles:
            raise ValueError("No event metadata found (missing div#signtitle)")

        for signtitle in signtitles:
            # Extract metadata from the table immediately after signtitle
            metadata_table = signtitle.find_next("table")
            if not metadata_table:
                continue

            metadata = self._parse_metadata(metadata_table)
            self.metadata_list.append(metadata)

            # Find the results table (table with id="table1")
            # It should be after the metadata table
            results_table = metadata_table.find_next("table", id="table1")
            if results_table:
                group_results = self._parse_results(results_table, metadata)
                all_results.append(group_results)

        # Combine all results into a single DataFrame
        if all_results:
            self._df_results = pd.concat(all_results, ignore_index=True)
        else:
            raise ValueError("No results tables found")

    def _parse_metadata(self, metadata_table) -> EventMetadata:
        """Extract event metadata from metadata table.

        Args:
            metadata_table: BeautifulSoup table element

        Returns:
            EventMetadata object

        Parses event information like session number, event name, time,
        and record times from the metadata table.
        """
        # Parse the metadata table
        df_meta = pd.read_html(StringIO(str(metadata_table)), header=None)[0]

        print(df_meta)

        # First row: 場次, 項目, 比賽時間
        row1 = df_meta.iloc[0]

        # Extract session number (場次)
        session = None
        re_session = r"場次[：:]\s*(\d+)"
        for cell in row1:
            match = re.search(re_session, str(cell))
            if match:
                session = match.group(1)
                break

        # Extract event name (項目)
        event_name = None
        re_event = r"項目：([高|國|\d+].*[生組|合組])([x\d]+.*[式|接力])\s+(計時決賽|預賽|決賽|$)"
        match = re.search(re_event, df_meta.iloc[0][1])
        print(df_meta.iloc[0][1])
        if match:
            event_level = match.group(1).strip()
            event_name = match.group(2).strip()
            event_type = match.group(3).strip()

        # Extract competition time (比賽時間)
        competition_time = None
        re_time = r"比賽時間[：:]\s*([\d/\s:]+)"
        for cell in row1:
            match = re.search(re_time, str(cell))
            if match:
                competition_time = match.group(1).strip()
                break

        # Second row: participant info, group info, records
        participants_info = None
        group_info = None
        record_meet = None
        record_standard = None

        if len(df_meta) > 1:
            row2 = df_meta.iloc[1]

            # Extract participant info (共X人取X名)
            re_participants = r"共(\d+)人取(\d+)名"
            for cell in row2:
                match = re.search(re_participants, str(cell))
                if match:
                    participants_info = f"共{match.group(1)}人取{match.group(2)}名"
                    break

            # Extract group info (第 X / Y 組)
            re_group = r"第\s*(\d+)\s*/\s*(\d+)\s*組"
            for cell in row2:
                match = re.search(re_group, str(cell))
                if match:
                    group_info = f"{match.group(1)}/{match.group(2)}"
                    break

            # Extract meet record (大會紀錄)
            re_meet = r"大會紀錄[：:]\s*([\d:.]+)"
            for cell in row2:
                match = re.search(re_meet, str(cell))
                if match:
                    record_meet = match.group(1)
                    break

            # Extract standard record (全中運標準)
            re_standard = r"全中運標準[：:]\s*([\d:.]+)"
            for cell in row2:
                match = re.search(re_standard, str(cell))
                if match:
                    record_standard = match.group(1)
                    break

        return EventMetadata(
            session=session or "",
            event_level=event_level or "",
            event_name=event_name or "",
            event_type=event_type or "",
            competition_time=competition_time,
            participants_info=participants_info,
            group_info=group_info,
            record_meet=record_meet,
            record_standard=record_standard,
        )

    def _parse_results(self, results_table, metadata: EventMetadata) -> pd.DataFrame:
        """Extract swimmer results from results table.

        Args:
            results_table: BeautifulSoup table element
            metadata: EventMetadata for this group

        Returns:
            DataFrame with parsed results

        Parses the results table containing swimmer information:
        檢錄, 水道, 單位名稱, 姓名, 參賽成績, 比賽成績, 名次, 備註
        """
        # Parse the results table
        df_results = pd.read_html(StringIO(str(results_table)), header=0)[0]

        # The table has these columns based on the HTML:
        # 檢 錄, 水 道, 單 位, 姓 名, 參賽成績, 比賽成績, 名 次, 總名次, 備 註

        # Rename columns to remove spaces and standardize
        column_mapping = {
            "檢 錄": "檢錄",
            "水 道": "水道",
            "單 位": "單位名稱",
            "姓 名": "姓名",
            "參賽成績": "參賽成績",
            "比賽成績": "比賽成績",
            "名 次": "名次",
            "總名次": "總名次",
            "備 註": "備註",
        }

        df_results = df_results.rename(columns=column_mapping)
        df_results = df_results.fillna("")

        # Add metadata columns for context
        df_results["場次"] = metadata.session
        df_results["歲級"] = metadata.event_level
        df_results["項目"] = metadata.event_name
        df_results["組別"] = metadata.group_info if metadata.group_info else ""

        # remove rows where both "單位名稱" and "姓名" are empty
        df_results = df_results[~((df_results["單位名稱"].str.strip() == "") & (df_results["姓名"].str.strip() == ""))]

        return df_results

    def get_metadata(self) -> List[EventMetadata]:
        """Get parsed event metadata for all groups.

        Returns:
            List of EventMetadata objects

        Raises:
            RuntimeError: If parse() hasn't been called yet
        """
        if not self.metadata_list:
            raise RuntimeError("Must call parse() before accessing metadata")
        return self.metadata_list

    def get_dataframe(self) -> pd.DataFrame:
        """Get parsed results as pandas DataFrame.

        Returns:
            DataFrame with columns: 檢錄, 組別, 水道, 單位名稱, 姓名, 參賽成績,
            比賽成績, 名次, , 備註, 場次, 項目, 比賽時間

        Raises:
            RuntimeError: If parse() hasn't been called yet

        Example:
            >>> report = TPSportReportSignPage.from_file('report.html').parse()
            >>> df = report.get_dataframe()
            >>> print(df.head())
        """
        if self._df_results is None:
            raise RuntimeError("Must call parse() before accessing results")
        return self._df_results.copy()  # Return copy to prevent external modifications

    def to_csv(self, output_path: str, **kwargs) -> None:
        """Export parsed data to CSV file.

        Args:
            output_path: Path to output CSV file
            **kwargs: Additional arguments passed to pd.DataFrame.to_csv()

        Example:
            >>> report.to_csv('output.csv', index=False, encoding='utf-8-sig')
        """
        df = self.get_dataframe()

        # Set default kwargs if not provided
        if "index" not in kwargs:
            kwargs["index"] = False
        if "encoding" not in kwargs:
            kwargs["encoding"] = "utf-8-sig"

        safe_to_csv(df, output_path, **kwargs)

    def __repr__(self) -> str:
        """String representation of parser object."""
        if self.metadata_list and self._df_results is not None:
            event_name = self.metadata_list[0].event_name if self.metadata_list else "unknown"
            return f"TPSportReportSignPage(event={event_name}, groups={len(self.metadata_list)}, results={len(self._df_results)})"
        return "TPSportReportSignPage(unparsed)"
