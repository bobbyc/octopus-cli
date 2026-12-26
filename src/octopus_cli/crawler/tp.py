from __future__ import annotations

import re
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

import pandas as pd

from .session_api import SessionAPIHandler
from .time import convert_time_format, df_standardize_time_record
from octopus_cli.tool.path_safety import safe_output_path
from octopus_cli.tool.schema import STANDARD_RESULT_COLUMNS, standardize_result_df


__all__ = [
    "Competition",
    "Level",
    "Event",
    "Query",
    "HISTORY_GENDERS",
    "TPDSportAPIHander",
    "TPESportAPIHander",
    "tp_parse_rank_string",
    "tp_convert_json_to_dataframe",
    "tp_convert_scoreview_to_dataframe",
    "tp_convert_teamview_to_dataframe",
    "tp_convert_to_standard_schema",
    "tp_handbook_parse_event_title",
]


STANDARD_RESULT_COLUMNS = list(STANDARD_RESULT_COLUMNS)
HISTORY_GENDERS: tuple[str, ...] = ("M", "F", "X")


HEAT_COLUMNS: List[str] = ["日期", "開賽時間", "歲級", "項目", "組別", "水道", "姓名", "單位名稱", "賽事"]


@dataclass(frozen=True)
class Competition:
    """Represents a TP competition label used for CSV output."""

    id: str
    name: str
    year: int
    area_id: Optional[str] = None


@dataclass(frozen=True)
class Level:
    """Represents a TP level, which maps to gender/group (TmId)."""

    id: str
    name: str


@dataclass(frozen=True)
class Event:
    """Represents a TP event for a given TmId, identified by ItemId."""

    id: str  # ItemId
    name: str  # human-readable Item
    tm_id: str  # TmId


@dataclass(frozen=True)
class Query:
    competition: Competition
    level_id: str
    event_id: str

class TPBaseAPIHandler(SessionAPIHandler):
    area_map = {
        "1": "東區",
        "2": "西區",
        "3": "南區",
        "4": "北區",
    }

    gender_map = {
        "M": "男子組",
        "F": "女子組",
        "X": "男女混合組",
    }

    def __init__(
        self,
        *,
        base_url: str,
        year: int,
        area_id: Optional[str] = None,
        cache_dir: Optional[str] = None,
        fixture_dir: Optional[str] = None,
        request_delay: float = 0.15,
    ):
        super().__init__(base_url=base_url.rstrip("/"), init_url=None, cache_dir=cache_dir)
        self.year = year
        self.area_id = area_id
        self.fixture_dir = Path(fixture_dir) if fixture_dir else None
        self.request_delay = max(0.0, float(request_delay))
        self._has_made_live_request = False
        self._events_cache: Optional[List[Event]] = None

    def get_gender_string(self, gender):
        return TPBaseAPIHandler.gender_map[gender]

    def get_area_string(self, area):
        return TPBaseAPIHandler.area_map[area]

    def _read_fixture_json(self, filename: str) -> Optional[Any]:
        if not self.fixture_dir:
            return None
        path = safe_output_path(self.fixture_dir, filename, fallback="fixture.json")
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def _fetch_json_fixture_or_network(self, *, url: str, fixture_name: str) -> Any:
        fixture_data = self._read_fixture_json(fixture_name)
        if fixture_data is not None:
            return fixture_data

        # Avoid sleep when reading directly from file cache
        cache_path = self._get_cache_path(url, extension=".json")
        if cache_path and Path(cache_path).exists():
            return self.fetch_json(url)

        if self._has_made_live_request and self.request_delay > 0:
            time.sleep(self.request_delay)
        self._has_made_live_request = True
        return self.fetch_json(url)

    def get_competition(self, year: Optional[int] = None, area_id: Optional[str] = None) -> Competition:
        raise NotImplementedError

    def get_levels(self) -> List[Level]:
        events = self.get_events()
        seen: set[str] = set()
        levels: List[Level] = []
        for e in events:
            if e.tm_id in seen:
                continue
            seen.add(e.tm_id)
            name = self.gender_map.get(e.tm_id, e.tm_id)
            levels.append(Level(id=e.tm_id, name=name))
        return levels

    def get_events(self) -> List[Event]:
        raise NotImplementedError

    def get_results(self, level_id: str, event_id: str) -> pd.DataFrame:
        raise NotImplementedError


class TPDSportAPIHander(TPBaseAPIHandler):

    def __init__(
        self,
        year: int,
        area: str,
        cache_dir: Optional[str] = None,
        fixture_dir: Optional[str] = None,
        request_delay: float = 0.15,
    ):
        super().__init__(
            base_url="https://dsport.tp.edu.tw/api",
            year=year,
            area_id=area,
            cache_dir=cache_dir,
            fixture_dir=fixture_dir,
            request_delay=request_delay,
        )

        # preserve legacy attribute name used by some scripts
        self.area = area

    def api_final_history(self, gender, data_file=None):
        """
        Fetches sports score data from the specified API endpoint.

        Args:
            year (int): The academic year for which to fetch data.
            area (str): The area ID for which to fetch data.
            gender (str): The gender ID for which to fetch data.

        Returns:
            dict: The data retrieved from the API in dictionary format.

        Returns Sample:
        [{
            "Item": "50公尺自由式",
            "lisRank": [
            "吳試庚<br/>(建安)<br/>31.54",
            "張試戊<br/>(範例國小)<br/>33.98",
            "\t王測甲<br/>(大安)<br/>34.10",
            "陳試丙<br/>(幸安)<br/>34.38",
            "王試甲<br/>(復興)<br/>34.99",
            "劉試測<br/>(溪口)<br/>35.10",
            "劉試辛<br/>(萬興)<br/>35.28",
            "黃試己<br/>(景興)<br/>35.83"
            ]
        },]

        """
        url = f"{self.base_url}/swscorebk/SctableList?Acyear={self.year}&AreaId={self.area}&TmId={gender}"
        fixture_name = f"sctablelist_year_{self.year}_area_{self.area}_tm_{gender}.json"
        return self._fetch_json_fixture_or_network(url=url, fixture_name=fixture_name)

    def api_event_list(self, data_file=None):
        url = f"{self.base_url}/cttime/CtimeList?AreaId={self.area}&SkId=sw&GroupId="
        fixture_name = f"ctimelist_area_{self.area}.json"
        return self._fetch_json_fixture_or_network(url=url, fixture_name=fixture_name)

    def api_item_list(self, data_file=None):
        url = f"{self.base_url}/aditem/ScpostList?AreaId={self.area}&SkId=sw&GroupId="
        fixture_name = f"scpostlist_area_{self.area}.json"
        return self._fetch_json_fixture_or_network(url=url, fixture_name=fixture_name)

    def api_event_rank(self, gender, itemId, data_file=None):
        url = f"{self.base_url}/swscore/ScoreView?AreaId={self.area}&TmId={gender}&ItemId={itemId}&Ctype=LC&Sort=Rank"
        fixture_name = f"scoreview_area_{self.area}_tm_{gender}_item_{itemId}.json"
        return self._fetch_json_fixture_or_network(url=url, fixture_name=fixture_name)

    def api_event_group_list(self, gender: str, itemId: str, data_file=None):
        """Fetch the DSport swim score list (grouped by lane/order) for a given TmId+ItemId.

        This corresponds to the DSport UI endpoint:
        `swscore/ScoreList?AreaId=...&TmId=...&ItemId=...&Sort=TmNo`.
        """
        url = (
            f"{self.base_url}/swscore/ScoreList?AreaId={self.area}&TmId={gender}&ItemId={itemId}&Sort=TmNo"
        )
        fixture_name = f"scorelist_area_{self.area}_tm_{gender}_item_{itemId}.json"
        return self._fetch_json_fixture_or_network(url=url, fixture_name=fixture_name)

    def api_check_heats_published(self) -> bool:
        """`admain/CheckOpdv/{AreaId}`: whether the heat sheet (dvview) is published for the area."""
        url = f"{self.base_url}/admain/CheckOpdv/{self.area}"
        data = self._fetch_json_fixture_or_network(url=url, fixture_name=f"checkopdv_area_{self.area}.json")
        return data is True or str(data).strip().lower() == "true"

    def api_school_heats(self, keyword: str):
        """`swteam/SwteamQuery`: all heat/lane entries of a school across every event."""
        from urllib.parse import quote

        url = f"{self.base_url}/swteam/SwteamQuery?AreaId={self.area}&keyword={quote(keyword)}"
        fixture_name = f"swteamquery_area_{self.area}.json"
        return self._fetch_json_fixture_or_network(url=url, fixture_name=fixture_name)

    def _heat_schedule(self) -> Dict[tuple, Dict[str, str]]:
        """Map (TmId, Item) -> schedule info from CtimeList."""
        out: Dict[tuple, Dict[str, str]] = {}
        for row in self.api_event_list() or []:
            out[(str(row.get("TmId")), str(row.get("Item")))] = {
                "日期": str(row.get("Scdate") or "")[:10],
                "集合時間": str(row.get("Rtime") or ""),
                "開賽時間": str(row.get("Ctime") or ""),
            }
        return out

    def get_heats(self, school: Optional[str] = None) -> pd.DataFrame:
        """Return heat/lane assignments as a DataFrame (HEAT_COLUMNS).

        With `school`, uses the single `SwteamQuery` request; otherwise iterates
        `ScoreList` for every event.
        """
        comp = self.get_competition()
        schedule = self._heat_schedule()
        rows: List[Dict[str, str]] = []

        if school:
            for r in self.api_school_heats(school) or []:
                item = str(r.get("Item", ""))
                tm_id = str(r.get("TmId", ""))
                rows.append(self._heat_row(comp.name, tm_id, item, r, schedule))
        else:
            for event in self.get_events():
                raw = self.api_event_group_list(event.tm_id, event.id)
                for r in raw or []:
                    rows.append(self._heat_row(comp.name, event.tm_id, event.name, r, schedule))

        df = pd.DataFrame(rows, columns=HEAT_COLUMNS)
        if df.empty:
            return df
        df["_h"] = pd.to_numeric(df["組別"], errors="coerce")
        df["_l"] = pd.to_numeric(df["水道"], errors="coerce")
        df = df.sort_values(["日期", "開賽時間", "歲級", "項目", "_h", "_l"], kind="stable")
        return df.drop(columns=["_h", "_l"]).reset_index(drop=True)

    def _heat_row(self, comp_name, tm_id, item, r, schedule) -> Dict[str, str]:
        sch = schedule.get((tm_id, item), {})
        return {
            "日期": sch.get("日期", ""),
            "開賽時間": sch.get("開賽時間", ""),
            "歲級": self.gender_map.get(tm_id, tm_id),
            "項目": item,
            "組別": str(r.get("TmNo") or "").strip(),
            "水道": str(r.get("RdNo") or "").strip(),
            "姓名": str(r.get("Name") or "").strip(),
            "單位名稱": str(r.get("Abbname") or "").strip(),
            "賽事": comp_name,
        }

    # New typed API
    def get_competition(self, year: Optional[int] = None, area_id: Optional[str] = None) -> Competition:
        y = int(year if year is not None else self.year)
        a = area_id if area_id is not None else self.area
        comp_id = f"{y}-{a}"
        comp_name = f"{y}北市小{self.get_area_string(a)}"
        return Competition(id=comp_id, name=comp_name, year=y, area_id=a)

    def get_events(self) -> List[Event]:
        if self._events_cache is not None:
            return list(self._events_cache)

        event_list = self.api_event_list()
        item_list = self.api_item_list()

        if not isinstance(event_list, list) or not isinstance(item_list, list):
            return []

        df_event = pd.DataFrame(event_list)
        df_item = pd.DataFrame(item_list)

        if df_event.empty or df_item.empty:
            return []

        if not {"TmId", "Item"}.issubset(df_event.columns) or not {"Item", "ItemId"}.issubset(df_item.columns):
            return []

        df_event = df_event[["TmId", "Item"]].copy()
        df_item = df_item[["Item", "ItemId"]].copy()

        item_map: Dict[str, str] = {str(row["Item"]): str(row["ItemId"]) for _, row in df_item.iterrows()}

        out: List[Event] = []
        for _, row in df_event.iterrows():
            name = str(row["Item"])
            tm_id = str(row["TmId"])
            item_id = item_map.get(name)
            if not item_id:
                continue
            out.append(Event(id=str(item_id), name=name, tm_id=tm_id))

        self._events_cache = out
        return list(out)

    def get_results(self, level_id: str, event_id: str) -> pd.DataFrame:
        comp = self.get_competition()
        raw = self.api_event_rank(level_id, event_id)
        df = tp_convert_scoreview_to_dataframe(raw)

        level_name = self.gender_map.get(level_id, level_id)
        out = tp_convert_to_standard_schema(
            df,
            level_name=level_name,
            event_name="",
            competition_name=comp.name,
        )

        # Fill event name if we can resolve it
        events = self.get_events()
        event_name = next((e.name for e in events if e.id == str(event_id) and e.tm_id == str(level_id)), "")
        if event_name:
            out["項目"] = event_name

        return out


class TPESportAPIHander(TPBaseAPIHandler):

    def __init__(
        self,
        year: int,
        cache_dir: Optional[str] = None,
        fixture_dir: Optional[str] = None,
        request_delay: float = 0.15,
    ):
        super().__init__(
            base_url="https://esport.tp.edu.tw/api",
            year=year,
            area_id=None,
            cache_dir=cache_dir,
            fixture_dir=fixture_dir,
            request_delay=request_delay,
        )

    def api_final_history(self, gender, data_file=None):
        """
        Fetches sports score data from the specified API endpoint.

        Args:
            year (int): The academic year for which to fetch data.
            area (str): The area ID for which to fetch data.
            gender (str): The gender ID for which to fetch data.

        Returns:
            dict: The data retrieved from the API in dictionary format.

        Returns Sample:
        [{
            "Item": "50公尺自由式",
            "lisRank": [
            "吳試庚<br/>(建安)<br/>31.54",
            "張試戊<br/>(範例國小)<br/>33.98",
            "\t王測甲<br/>(大安)<br/>34.10",
            "陳試丙<br/>(幸安)<br/>34.38",
            "王試甲<br/>(復興)<br/>34.99",
            "劉試測<br/>(溪口)<br/>35.10",
            "劉試辛<br/>(萬興)<br/>35.28",
            "黃試己<br/>(景興)<br/>35.83"
            ]
        },]

        """
        url = f"{self.base_url}/swscorebk/SctableList?Acyear={self.year}&TmId={gender}"
        fixture_name = f"sctablelist_year_{self.year}_tm_{gender}.json"
        return self._fetch_json_fixture_or_network(url=url, fixture_name=fixture_name)

    def api_event_list(self):
        url = f"{self.base_url}/cttime/CtimeList?SkId=sw"
        fixture_name = "ctimelist.json"
        return self._fetch_json_fixture_or_network(url=url, fixture_name=fixture_name)

    def api_item_list(self):
        url = f"{self.base_url}/aditem/ScpostList?SkId=sw"
        fixture_name = "scpostlist.json"
        return self._fetch_json_fixture_or_network(url=url, fixture_name=fixture_name)

    def api_event_rank(self, gender, itemId):
        url = f"{self.base_url}/swscore/ScoreView?TmId={gender}&ItemId={itemId}&Ctype=LC&Sort=Rank"
        fixture_name = f"scoreview_tm_{gender}_item_{itemId}.json"
        return self._fetch_json_fixture_or_network(url=url, fixture_name=fixture_name)

    # New typed API
    def get_competition(self, year: Optional[int] = None, area_id: Optional[str] = None) -> Competition:
        y = int(year if year is not None else self.year)
        comp_id = f"{y}"
        comp_name = f"{y}北市小"
        return Competition(id=comp_id, name=comp_name, year=y, area_id=None)

    def get_events(self) -> List[Event]:
        if self._events_cache is not None:
            return list(self._events_cache)

        event_list = self.api_event_list()
        item_list = self.api_item_list()

        if not isinstance(event_list, list) or not isinstance(item_list, list):
            return []

        df_event = pd.DataFrame(event_list)
        df_item = pd.DataFrame(item_list)

        if df_event.empty or df_item.empty:
            return []

        if not {"TmId", "Item"}.issubset(df_event.columns) or not {"Item", "ItemId"}.issubset(df_item.columns):
            return []

        df_event = df_event[["TmId", "Item"]].copy()
        df_item = df_item[["Item", "ItemId"]].copy()

        item_map: Dict[str, str] = {str(row["Item"]): str(row["ItemId"]) for _, row in df_item.iterrows()}

        out: List[Event] = []
        for _, row in df_event.iterrows():
            name = str(row["Item"])
            tm_id = str(row["TmId"])
            item_id = item_map.get(name)
            if not item_id:
                continue
            out.append(Event(id=str(item_id), name=name, tm_id=tm_id))

        self._events_cache = out
        return list(out)

    def get_results(self, level_id: str, event_id: str) -> pd.DataFrame:
        comp = self.get_competition()
        raw = self.api_event_rank(level_id, event_id)
        df = tp_convert_scoreview_to_dataframe(raw)

        level_name = self.gender_map.get(level_id, level_id)
        out = tp_convert_to_standard_schema(
            df,
            level_name=level_name,
            event_name="",
            competition_name=comp.name,
        )

        events = self.get_events()
        event_name = next((e.name for e in events if e.id == str(event_id) and e.tm_id == str(level_id)), "")
        if event_name:
            out["項目"] = event_name

        return out

def tp_parse_rank_string(rank):
    """
    Parses a rank string to extract the name, school, and time.

    Args:
        rank (str): A string containing the rank information in the format
                    "name<br/>(school)<br/>time".

    Returns:
        tuple: A tuple containing the name (str), school (str), and time (str)
               in the format "HH:MM:SS.ss".

    Returns Sample:
    - "吳試庚<br/>(建安)<br/>31.54"
    - 林試丁<br/>李測乙<br/>王試甲<br/>李試乙<br/>(復興)<br/>3:08.77
    """

    if rank is None or rank == "":
        return None, None, None

    regex = r"(.*)<br/>\((.+)\)<br/>(.+)"
    result = re.match(regex, rank)
    if not result:
        return None, None, None
    # process name
    # print(rank)
    name = result.group(1)
    name = name.replace("\t", "")
    name = name.replace("<br/>", " ")

    #
    school = result.group(2)

    # process time, and cut <br/> and rest from time
    time = result.group(3)
    time = convert_time_format(time)

    return name, school, time


def tp_convert_json_to_dataframe(json_data):
    """Convert DSport/ESport history JSON data to a pandas DataFrame."""

    cols = ["名次", "項目", "姓名", "單位名稱", "比賽成績", "備註"]
    if not json_data or not isinstance(json_data, list):
        return pd.DataFrame(columns=cols)

    rows: list[dict[str, str]] = []
    for entry in json_data:
        if not isinstance(entry, dict):
            continue
        event_name = str(entry.get("Item") or "").strip()
        ranks = entry.get("lisRank") or []
        if not isinstance(ranks, list):
            continue
        for idx, rank_str in enumerate(ranks[:8], start=1):
            name, school, record = tp_parse_rank_string(rank_str)
            if name is None and school is None:
                continue
            rows.append({
                "名次": str(idx),
                "項目": event_name,
                "姓名": name or "",
                "單位名稱": school or "",
                "比賽成績": record or "",
                "備註": "",
            })

    return pd.DataFrame(rows, columns=cols)


def tp_convert_to_standard_schema(
    df: pd.DataFrame,
    *,
    level_name: str,
    event_name: str,
    competition_name: str,
) -> pd.DataFrame:
    """Normalize a TP result DataFrame into the unified 9-column standard schema."""
    out = df.copy()
    for col in ["姓名", "單位名稱"]:
        if col not in out.columns:
            out[col] = ""
    out["姓名"] = out["姓名"].fillna("").astype(str)
    out["單位名稱"] = out["單位名稱"].fillna("").astype(str)
    out = out[~((out["姓名"].str.strip() == "") & (out["單位名稱"].str.strip() == ""))]

    return standardize_result_df(
        out,
        meet_name=competition_name,
        age_level=level_name,
        event_name=event_name or None,
        default_match_type="決賽",
        normalize_time=True,
    )

def tp_convert_scoreview_to_dataframe(json_data):
    """
    Converts JSON data from a score view into a pandas DataFrame with standardized column names and formats.

    Args:
        json_data (dict or list): The JSON data to convert, typically a list of dictionaries where each dictionary represents a row.

    Returns:
        pd.DataFrame: A pandas DataFrame with the following columns:
            - 單位名稱
            - 姓名
            - 比賽成績
            - 分組名次
            - 名次
            - 備註

    The function performs the following transformations:
        - Converts the JSON data into a DataFrame.
        - Cleans the "Name" column by removing HTML line breaks and stripping whitespace.
        - Reorders the columns to a specified order.
        - Renames the columns to Chinese names.
        - Standardizes the time record in the "比賽成績" column using the df_standardize_time_record function.
    """

    if not isinstance(json_data, list) or not json_data:
        return pd.DataFrame(columns=["單位名稱", "姓名", "比賽成績", "分組名次", "名次", "備註"])
    df = pd.DataFrame(json_data)
    if df.empty:
        return pd.DataFrame(columns=["單位名稱", "姓名", "比賽成績", "分組名次", "名次", "備註"])
    # cell value in "Name" column may contain "<br/>" for relay teammates
    if "Name" in df.columns:
        df["Name"] = (
            df["Name"]
            .fillna("")
            .astype(str)
            .str.replace(r"<br\s*/?>", " ", regex=True)
            .str.replace(r"\s+", " ", regex=True)
            .str.strip()
        )

    # reordering the columns
    expected = ["Abbname", "Name", "Score", "dRank", "Rank", "Remark"]
    for c in expected:
        if c not in df.columns:
            df[c] = ""
    df = df[expected]
    df = df.rename(columns={"Abbname": "單位名稱", "Name": "姓名", "Score": "比賽成績", "dRank": "分組名次", "Rank": "名次", "Remark": "備註"})
    df = df_standardize_time_record(df, column_name="比賽成績")
    return df


def tp_convert_teamview_to_dataframe(json_data):
    """Convert DSport `swscore/ScoreList` JSON into a DataFrame for teamview exports.

    The ScoreList payload includes heat/round and lane/order fields (`RdNo`, `TmNo`), along
    with competitor identity fields (`Name`, `Abbname`).

    Returns a DataFrame with columns:
      - 項次 (from RdNo)
      - 水道 (from TmNo)
      - 姓名 (from Name)
      - 單位名稱 (from Abbname)
    """

    df = pd.DataFrame(json_data)
    if df.empty:
        return pd.DataFrame(columns=["項次", "水道", "姓名", "單位名稱"])

    expected = ["RdNo", "TmNo", "Name", "Abbname"]
    for c in expected:
        if c not in df.columns:
            df[c] = ""

    df = df[expected].copy()
    df = df.rename(columns={"RdNo": "項次", "TmNo": "水道", "Name": "姓名", "Abbname": "單位名稱"})
    for col in ["項次", "水道", "姓名", "單位名稱"]:
        df[col] = df[col].fillna("").astype(str).str.strip()
    return df


def tp_handbook_parse_event_title(event_title):
    """
    Parses the event title to extract specific components.

    The event title is expected to be in the format:
    "項次<項次>. <歲級><項目>，<組數>組 (大會紀錄： <時間>)"

    Example:
    "項次3. 男女混合組4x50公尺男女混合自由式接力，1／2組 (大會紀錄： 2:07.78)"

    Args:
        event_title (str): The event title string to be parsed.

    Returns:
        tuple: A tuple containing the following elements:
            - 項次 (str): The event number.
            - 歲級 (str): The group category (e.g., 男生組, 女生組, 男女混合組).
            - 項目 (str): The event type (e.g., 4x50公尺男女混合自由式接力).
            - 分組 (str): The group number.
            - 組數 (str): The total number of groups.
            If the event title does not match the expected format, returns (None, None, None, None, None).
    """
    #
    # 項次3. 男女混合組4x50公尺男女混合自由式接力，1／2組 (大會紀錄： 2:07.78)
    # 項次3. 男女混合組4x50公尺男女混合自由式接力，2／2組 (大會紀錄： 2:07.78)

    # parse the event title as "項次", "歲級", "項目", "組數"
    re_event = re.compile(r"項次(\d+)\. (男生組|女生組|男女混合組)(.*[式|接力])，(\d+)／(\d+)組")

    # return as turple
    matches = re_event.match(event_title)
    if matches:
        return matches.group(1), matches.group(2), matches.group(3), matches.group(4), matches.group(5)

    return None, None, None, None, None
