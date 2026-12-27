"""Unified CSV schema definitions and DataFrame normalization helpers."""

from __future__ import annotations

import re
from typing import Any, Iterable, Optional
import pandas as pd

from octopus_cli.crawler.time import df_standardize_time_record

_DASH_ONLY_RE = re.compile(r"^-+$")
_FORMULA_PREFIX_CHARS = ("=", "+", "@")


def sanitize_csv_cell(value: Any) -> Any:
    """Neutralize spreadsheet formula triggers in string CSV cell values.

    Strings starting with ``=``, ``+``, ``@``, ``\\t``, ``\\r``, or ``-`` (except
    plain dash placeholders such as ``"-"`` or ``"---"``) are prefixed with a
    single quote so spreadsheet applications treat them as literal text.
    """
    if not isinstance(value, str) or not value:
        return value

    if value[0] in ("\t", "\r"):
        return f"'{value}"

    stripped = value.lstrip(" \t\r\n")
    if not stripped:
        return value

    if stripped[0] in _FORMULA_PREFIX_CHARS:
        return f"'{value}"

    if stripped[0] == "-" and not _DASH_ONLY_RE.fullmatch(stripped):
        return f"'{value}"

    return value


def sanitize_csv_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of ``df`` with spreadsheet formula triggers neutralized."""
    out = df.copy()
    out.columns = [sanitize_csv_cell(col) if isinstance(col, str) else col for col in out.columns]
    for col in out.columns:
        series = out[col]
        if pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series):
            out[col] = series.map(sanitize_csv_cell)
    return out


def safe_to_csv(df: pd.DataFrame, path_or_buf: Any, *args: Any, **kwargs: Any) -> Any:
    """Write ``df`` to CSV after neutralizing spreadsheet formula injection cells."""
    return sanitize_csv_dataframe(df).to_csv(path_or_buf, *args, **kwargs)


STANDARD_RESULT_COLUMNS: list[str] = [
    "名次",
    "歲級",
    "項目",
    "姓名",
    "單位名稱",
    "比賽成績",
    "備註",
    "賽事",
    "賽制",
]

STANDARD_HEATSHEET_COLUMNS: list[str] = [
    "項次",
    "歲級",
    "項目",
    "組次",
    "組數",
    "水道",
    "姓名",
    "單位名稱",
    "報名成績",
    "比賽成績",
    "備註",
]

_COMMON_COLUMN_ALIASES: dict[str, str] = {
    "選手": "姓名",
    "運動員": "姓名",
    "參賽者": "姓名",
    "單位": "單位名稱",
    "泳隊名稱": "單位名稱",
    "成績": "比賽成績",
    "決賽成績": "比賽成績",
    "賽別": "賽制",
    "註記": "備註",
    "競賽項目": "項目",
}


def standardize_result_df(
    df: pd.DataFrame,
    *,
    meet_name: Optional[str] = None,
    age_level: Optional[str] = None,
    event_name: Optional[str] = None,
    match_type: Optional[str] = None,
    default_match_type: str = "",
    normalize_time: bool = True,
    clean_name_spaces: bool = True,
    extra_columns: Optional[Iterable[str]] = None,
) -> pd.DataFrame:
    """Normalize any crawler result DataFrame into ``STANDARD_RESULT_COLUMNS``.

    Args:
        df: Source DataFrame.
        meet_name: Optional value to assign to ``賽事``.
        age_level: Optional value to assign to ``歲級``.
        event_name: Optional value to assign to ``項目``.
        match_type: Optional value to force into ``賽制``.
        default_match_type: Fallback value for ``賽制`` when missing/empty.
        normalize_time: Normalize ``比賽成績`` to ``HH:MM:SS.ss``.
        clean_name_spaces: Normalize full-width spaces and trim ``姓名``.
        extra_columns: Optional additional columns to keep after standard columns.
    """
    if df is None or df.empty:
        cols = list(STANDARD_RESULT_COLUMNS)
        if extra_columns:
            cols.extend(c for c in extra_columns if c not in cols)
        return pd.DataFrame(columns=cols)

    out = df.copy()
    out.columns = [str(c).strip() for c in out.columns]

    # Only rename aliases when the canonical target column is not already present.
    rename_map: dict[str, str] = {}
    for src_col, dst_col in _COMMON_COLUMN_ALIASES.items():
        if src_col in out.columns and dst_col not in out.columns and dst_col not in rename_map.values():
            rename_map[src_col] = dst_col
    if "組別" in out.columns and "歲級" not in out.columns and "歲級" not in rename_map.values():
        rename_map["組別"] = "歲級"
    if rename_map:
        out = out.rename(columns=rename_map)

    if meet_name is not None:
        out["賽事"] = str(meet_name)
    if age_level is not None:
        out["歲級"] = str(age_level)
    if event_name is not None:
        out["項目"] = str(event_name)
    if match_type is not None:
        out["賽制"] = str(match_type)

    if clean_name_spaces and "姓名" in out.columns:
        out["姓名"] = (
            out["姓名"]
            .fillna("")
            .astype(str)
            .str.replace("\u3000", " ", regex=False)
            .str.strip()
        )

    for col in STANDARD_RESULT_COLUMNS:
        if col not in out.columns:
            out[col] = ""

    if default_match_type:
        mask = out["賽制"].isna() | (out["賽制"].astype(str).str.strip() == "")
        out.loc[mask, "賽制"] = default_match_type

    if normalize_time and "比賽成績" in out.columns:
        out = df_standardize_time_record(out, column_name="比賽成績")

    target_cols = list(STANDARD_RESULT_COLUMNS)
    if extra_columns:
        for col in extra_columns:
            if col not in target_cols:
                if col not in out.columns:
                    out[col] = ""
                target_cols.append(col)

    out = out[target_cols].fillna("")
    for col in out.columns:
        out[col] = out[col].astype(str)

    return out
