"""
CTSA Swimming Competition Report Score Page Parser

This module provides object-oriented parsing of CTSA (Chinese Taipei Swimming Association)
competition report score HTML pages into structured data.

Example:
    >>> report = CTSAReportScorePage.from_file('report.html')
    >>> report.parse().to_csv('output.csv')

    >>> report = CTSAReportScorePage.from_url('https://ctsa.utk.com.tw/...')
    >>> metadata = report.get_metadata()
    >>> results = report.get_results()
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

CTSA_ALLOWED_HOSTS = ("ctsa.utk.com.tw",)


@dataclass
class EventMetadata:
    """Represents swimming competition event metadata.

    Attributes:
        event_index: Event sequence number (項次)
        age_level: Age/grade level category (歲級)
        event_name: Swimming event type (項目)
        match_type: Competition type (預賽/決賽/計時決賽) - (賽制)
        date: Event date
        record_meet: Meet record time
        record_national: National record time
    """
    event_index: str
    age_level: str
    event_name: str
    match_type: Optional[str] = None
    date: Optional[str] = None
    record_meet: Optional[str] = None
    record_national: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return asdict(self)


@dataclass
class SwimmerResult:
    """Represents individual swimmer competition result.

    Attributes:
        group: Heat/group number (組別)
        lane: Lane number (水道)
        team: School/club affiliation (單位名稱)
        name: Swimmer name (姓名)
        time: Swimming time result (比賽成績)
        rank: Final ranking (名次)
        points: Points awarded (積分)
        notes: Additional notes/remarks (備註)
    """
    group: int
    lane: int
    team: str
    name: str
    time: str
    rank: Optional[int] = None
    points: int = 0
    notes: str = ""

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return asdict(self)


class CTSAReportScorePage:
    """Parser for CTSA swimming competition report score HTML pages.

    This class parses CTSA competition report score pages and extracts structured data
    including event metadata and individual swimmer results.

    Attributes:
        html_content: Raw HTML content string
        soup: BeautifulSoup parsed HTML object
        metadata: Parsed event metadata
        results: List of parsed swimmer results

    Example:
        >>> report = CTSAReportScorePage.from_file('report.html')
        >>> report.parse()
        >>> df = report.to_dataframe()
        >>> report.to_csv('output.csv')

        >>> report = CTSAReportScorePage.from_url('https://ctsa.utk.com.tw/...')
        >>> report.parse().to_csv('output.csv')
    """

    def __init__(self, html_content: str):
        """Initialize parser with HTML content.

        Args:
            html_content: Raw HTML string from CTSA report score page
        """
        self.html_content = html_content
        self.soup: Optional[BeautifulSoup] = None
        self.metadata: Optional[EventMetadata] = None
        self._df_results: Optional[pd.DataFrame] = None
        self._tables: List = []

    @classmethod
    def from_file(cls, file_path: str) -> 'CTSAReportScorePage':
        """Factory method to create parser from HTML file.

        Args:
            file_path: Path to HTML file

        Returns:
            CTSAReportScorePage instance

        Example:
            >>> report = CTSAReportScorePage.from_file('report.html')
        """
        path = Path(file_path)
        with open(path, 'r', encoding='utf-8') as f:
            html_content = f.read()
        return cls(html_content)

    @classmethod
    def from_url(cls, url: str, timeout: int = 30, encoding: str = 'utf-8') -> 'CTSAReportScorePage':
        """Factory method to create parser by fetching HTML from URL.

        Args:
            url: URL to CTSA report score page
            timeout: Request timeout in seconds (default: 30)
            encoding: HTML encoding (default: 'utf-8')

        Returns:
            CTSAReportScorePage instance

        Raises:
            requests.RequestException: If HTTP request fails
            requests.Timeout: If request times out

        Example:
            >>> url = 'https://ctsa.utk.com.tw/CTSA/public/race/Report_Score.aspx?id=2870'
            >>> report = CTSAReportScorePage.from_url(url)
            >>> report.parse().to_csv('output.csv')
        """
        safe_url = validate_url(url, allowed_hosts=CTSA_ALLOWED_HOSTS, allowed_schemes=("https",))
        response = requests.get(safe_url, timeout=timeout)
        response.raise_for_status()  # Raise exception for bad status codes
        response.encoding = encoding
        html_content = response.text
        return cls(html_content)

    def parse(self) -> 'CTSAReportScorePage':
        """Parse HTML content and extract all data.

        This method orchestrates the parsing workflow:
        1. Parse HTML with BeautifulSoup
        2. Extract event metadata
        3. Extract swimmer results

        Returns:
            Self for method chaining

        Raises:
            ValueError: If HTML structure is invalid
        """
        self._parse_html()
        self._parse_metadata()
        self._parse_results()
        return self

    def _parse_html(self) -> None:
        """Parse HTML content with BeautifulSoup."""
        self.soup = BeautifulSoup(self.html_content, 'lxml')
        self._tables = self.soup.find_all('table')

        if len(self._tables) < 2:
            raise ValueError(f"Expected at least 2 tables, found {len(self._tables)}")

    def _parse_metadata(self) -> None:
        """Extract event metadata from first table.

        Parses event number, age level, event name, match type (賽制), date,
        and record times from the metadata table.
        """
        # Parse the first table into a DataFrame
        t0 = pd.read_html(StringIO(str(self._tables[0])), header=None)[0]

        item_match = t0[0][0]
        item_event = t0[1][0]
        item_time = t0[2][0]

        # Extract event number (項次)
        re_match = r"項次：(\d+)"
        match = re.search(re_match, item_match)
        if not match:
            raise ValueError(f"Failed to parse event number from: {item_match}")
        event_index = match.group(1)

        # Extract age level, event name, and match type (項目)
        # Improved regex to handle cases like: "18及以上歲級男子組4×100公尺自由式接力 計時決賽"
        # Strategy: 
        # 1. Identify match type at end (optional)
        # 2. Split remaining string into Age Group (ends with "組") and Event Name
        
        match_types_pattern = r"(預賽|決賽|慢組計時決賽|快組計時決賽|計時決賽|準決賽)"
        clean_event_text = item_event.replace("項目：", "").strip()
        
        match_type = None
        # Check for match type at the end
        m_type = re.search(rf"\s+{match_types_pattern}$", clean_event_text)
        if m_type:
            match_type = m_type.group(1)
            remaining = clean_event_text[:m_type.start()].strip()
        else:
            remaining = clean_event_text
            
        # Split Age and Event Name
        # Age group usually ends with "組"
        m_age = re.match(r"^(.*?組)(.*)$", remaining)
        if m_age:
            age_level = m_age.group(1).strip()
            event_name = m_age.group(2).strip()
        else:
            # Fallback
            age_level = ""
            event_name = remaining

        # Extract date (時間)
        re_date = r"時間：([\d/]+)"
        match = re.search(re_date, item_time)
        date = match.group(1) if match else None

        # Extract records from second row of first table
        record_meet = None
        record_national = None
        if len(t0) > 1 and len(t0.columns) > 2:
            record_text = t0[2][1] if 2 in t0.columns and len(t0) > 1 else ""

            # Extract meet record (大會紀錄)
            re_meet = r"大會紀錄[：:]\s*([\d:\.]+)"
            match = re.search(re_meet, str(record_text))
            if match:
                record_meet = match.group(1)

            # Extract national record (全國紀錄)
            re_national = r"全國紀錄[：:]\s*([\d:\.]+)"
            match = re.search(re_national, str(record_text))
            if match:
                record_national = match.group(1)

        self.metadata = EventMetadata(
            event_index=event_index,
            age_level=age_level,
            event_name=event_name,
            match_type=match_type,
            date=date,
            record_meet=record_meet,
            record_national=record_national
        )

    def __parse_qualifying_results(self) -> None:
        # Parse the second table into a DataFrame
        # columns=[ "組 別", "水 道", "單 位, "姓 名", "成 績", "名 次", "晉  級", "備 註"]
        t1 = pd.read_html(StringIO(str(self._tables[1])), header=0)[0]

        # Rename columns to standard names
        t1 = t1.rename(columns={
            "組 別": "組別",
            "水 道": "水道",
            "單 位": "單位名稱",
            "姓 名": "姓名",
            "成 績": "比賽成績",
            "名 次": "名次",
            "晉 級": "積分",
            "備 註": "備註",
        })
        return t1

    def __parse_results(self) -> None:
        # Parse the second table into a DataFrame
        # columns=[ "組 別", "水 道", "單 位, "姓 名", "成 績", "名 次", "積 分", "備 註"]
        t1 = pd.read_html(StringIO(str(self._tables[1])), header=0)[0]

        # Rename columns to standard names
        t1 = t1.rename(columns={
            "組 別": "組別",
            "水 道": "水道",
            "單 位": "單位名稱",
            "姓 名": "姓名",
            "成 績": "比賽成績",
            "名 次": "名次",
            "積 分": "積分",
            "備 註": "備註",
        })
        return t1

    def _parse_results(self) -> None:
        """Extract swimmer results from second table directly to DataFrame.

        Parses the results table containing swimmer information:
        group, lane, team, name, time, rank, points, and notes.
        Adds metadata columns to the DataFrame.
        """

        if self.metadata.match_type in ['預賽', '快組計時預賽', '快組計時決賽']:
            t1 = self.__parse_qualifying_results()
        else:
            #  '慢組計時決賽'
            t1 = self.__parse_results()

        # Fill NaN values
        t1["比賽成績"] = t1["比賽成績"].fillna("")
        t1["名次"] = t1["名次"].fillna("")
        t1["積分"] = t1["積分"].fillna(0)
        t1["備註"] = t1["備註"].fillna("")

        # Add metadata columns to DataFrame
        t1["項次"] = self.metadata.event_index
        t1["歲級"] = self.metadata.age_level
        t1["項目"] = self.metadata.event_name
        t1["賽制"] = self.metadata.match_type

        # Reorder columns
        columns = ["組別", "水道", "單位名稱", "姓名", "比賽成績", "名次",
                   "積分", "備註", "項次", "歲級", "項目", "賽制"]
        t1 = t1[columns]

        # Store as internal DataFrame
        self._df_results = t1


    def get_metadata(self) -> EventMetadata:
        """Get parsed event metadata.

        Returns:
            EventMetadata object

        Raises:
            RuntimeError: If parse() hasn't been called yet
        """
        if self.metadata is None:
            raise RuntimeError("Must call parse() before accessing metadata")
        return self.metadata

    def get_dataframe(self) -> pd.DataFrame:
        """Get parsed results as pandas DataFrame.

        Returns:
            DataFrame with columns: 組別, 水道, 單位名稱, 姓名, 比賽成績,
            名次, 積分, 備註, 項次, 歲級, 項目, 日期

        Raises:
            RuntimeError: If parse() hasn't been called yet

        Example:
            >>> report = CTSAReportScorePage.from_file('report.html').parse()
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
        if 'index' not in kwargs:
            kwargs['index'] = False
        if 'encoding' not in kwargs:
            kwargs['encoding'] = 'utf-8-sig'

        safe_to_csv(df, output_path, **kwargs)

    def __repr__(self) -> str:
        """String representation of parser object."""
        if self.metadata and self._df_results is not None:
            return f"CTSAReportScorePage(event={self.metadata.event_name}, results={len(self._df_results)})"
        return "CTSAReportScorePage(unparsed)"
