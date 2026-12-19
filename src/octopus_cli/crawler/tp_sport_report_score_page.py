from __future__ import annotations

import re
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from typing import Optional

import pandas as pd
from bs4 import BeautifulSoup


__all__ = [
    "EventMetadata",
    "TPSportReportScorePage",
]


@dataclass(frozen=True)
class EventMetadata:
    """Metadata parsed from a TP-SPORT Report_Score page."""

    session: str
    age_level: str
    event_name: str
    event_type: str
    date: str
    participants_info: str
    record_meet: str


class TPSportReportScorePage:
    """Parser for TP-SPORT swimming `Report_Score.aspx?id=...` HTML pages.

    This parser is intentionally minimal and preserves the legacy raw output columns
    produced by `crawler.tp_sport.tpsport_parse_html_report`.

    Raw dataframe columns (expected):
    - 單位名稱, 姓名, 比賽成績, 名次, 備註, 項次, 歲級, 項目
    """

    def __init__(self, html_content: str):
        self.html_content = html_content
        self._parsed = False
        self.metadata: Optional[EventMetadata] = None
        self._df: Optional[pd.DataFrame] = None

    @classmethod
    def from_file(cls, file_path: str | Path) -> "TPSportReportScorePage":
        path = Path(file_path)
        html = path.read_text(encoding="utf-8", errors="ignore")
        return cls(html)

    def parse(self) -> "TPSportReportScorePage":
        soup = BeautifulSoup(self.html_content, "lxml")
        tables = soup.find_all("table")
        if len(tables) < 2:
            raise ValueError("Not enough tables found in TP-SPORT Report_Score HTML")

        meta_table = tables[0]
        results_table = tables[1]

        tag_idx, age_level, event_name, event_type, date, participants_info, record_meet = self._parse_meta(meta_table)
        df_report = self._parse_results(results_table)

        # Preserve legacy columns (raw/source behavior)
        df_report["項次"] = tag_idx
        df_report["歲級"] = age_level
        df_report["項目"] = event_name
        df_report["賽制"] = event_type

        # Deterministic empties
        df_report = df_report.fillna("")

        self.metadata = EventMetadata(
            session=str(tag_idx),
            age_level=str(age_level),
            event_name=str(event_name),
            event_type=str(event_type),
            date=str(date),
            participants_info=str(participants_info),
            record_meet=str(record_meet),
        )
        self._df = df_report
        self._parsed = True
        return self

    def get_metadata(self) -> Optional[EventMetadata]:
        if not self._parsed:
            raise RuntimeError("Must call parse() before accessing metadata")
        return self.metadata

    def get_dataframe(self) -> pd.DataFrame:
        if not self._parsed or self._df is None:
            raise RuntimeError("Must call parse() before accessing dataframe")
        return self._df.copy()

    def _parse_meta(self, table) -> tuple[str, str, str, str, str, str, str]:
        df_meta = pd.read_html(StringIO(str(table)), header=None)[0]

        # Session/heat (場次)
        tag_idx = ""
        m = re.search(r"場次[：:]\s*(\d+)", str(df_meta.iloc[0][0]))
        if m:
            tag_idx = m.group(1)

        # Item line example: 項目：高中女生組400公尺自由式 計時決賽
        item_text = str(df_meta.iloc[0][1]) if df_meta.shape[1] > 1 else ""
        age_level = ""
        event_name = ""
        event_type = ""

        # Keep this permissive; raw columns are what matters.
        m = re.search(r"項目[：:]\s*(.+?)\s+(計時決賽|預賽|決賽)\s*$", item_text)
        if m:
            full_item = m.group(1).strip()
            event_type = m.group(2).strip()
            # Split age level vs event name heuristically.
            # Many pages are like: <歲級> + <距離/泳式/接力>
            m2 = re.search(r"^(.+?組)(.+)$", full_item)
            if m2:
                age_level = m2.group(1).strip()
                event_name = m2.group(2).strip()
            else:
                event_name = full_item
        else:
            # Fallback: try to split with older regex shape
            m3 = re.search(r"項目[：:]\s*(.+)$", item_text)
            if m3:
                full_item = m3.group(1).strip()
                m4 = re.search(r"^(.+?組)(.+)$", full_item)
                if m4:
                    age_level = m4.group(1).strip()
                    event_name = m4.group(2).strip()
                else:
                    event_name = full_item

        # Date/time (時間)
        date = ""
        for cell in df_meta.iloc[0].tolist():
            m = re.search(r"時間[：:]\s*([0-9]{2,3}/[0-9]{1,2}/[0-9]{1,2})", str(cell))
            if m:
                date = m.group(1)
                break

        participants_info = ""
        record_meet = ""
        if len(df_meta) > 1:
            row2 = " ".join(str(x) for x in df_meta.iloc[1].tolist())
            m = re.search(r"共\s*\d+組\s*\d+人取\s*\d+名", row2)
            if m:
                participants_info = m.group(0).strip()
            m = re.search(r"大會紀錄[：:]\s*([0-9:.]+)", row2)
            if m:
                record_meet = m.group(1).strip()

        return tag_idx, age_level, event_name, event_type, date, participants_info, record_meet

    def _parse_results(self, table) -> pd.DataFrame:
        df = pd.read_html(StringIO(str(table)), header=0)[0]
        df = df.rename(
            columns={
                "單 位": "單位名稱",
                "姓 名": "姓名",
                "成 績": "比賽成績",
                "名 次": "名次",
                "備 註": "備註",
            }
        )

        for col in ["比賽成績", "備註"]:
            if col in df.columns:
                df[col] = df[col].fillna("")

        # Keep all rows; existing raw parser keeps even if empty.
        return df
