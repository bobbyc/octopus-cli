import re
import pandas as pd
from io import StringIO
from typing import Tuple, Optional
from octopus_cli.crawler.time import df_standardize_time_record
from octopus_cli.tool.schema import standardize_result_df

LION_HEADER_PATTERN = re.compile(
    r"第\s*(\d+)\s*項"
    r"(?:\s*[\(（][^()（）]*?合併[^()（）]*?[\)）])?"
    r"\s*(\d+(?:-\d+)?歲(?:以上)?\s*[\u4e00-\u9fa5、]+組)"
    r"\s*(\d+公尺(?:\s*(?:蝶式|仰式|蛙式|捷式|自由式|混合式|接力|混合式接力|自由式接力))?)"
    r"(?:\s*第\s*(\d+)\s*/\s*(\d+)\s*組)?"
)


def lion_parse_event_title(event_title: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Parse event title from Lion Cup heat sheet.

    Returns:
        tuple: (項次, 歲級, 項目)
        Example:
            "第1項 7-8歲 女子組 50公尺 蝶式 第1/1組" -> ("1", "7-8歲女子組", "50公尺蝶式")
            "第8項 8歲 女子組 100公尺 仰式 第1/1組" -> ("8", "8歲女子組", "100公尺仰式")
    """
    m = LION_HEADER_PATTERN.search(event_title)
    if not m:
        # Fallback heuristic
        m2 = re.search(r"第\s*(\d+)\s*項\s*(.*?)(?:\s+第\s*\d+/\d+\s*組)?$", event_title)
        if m2:
            item = m2.group(1)
            rem = m2.group(2).strip()
            digit_m = re.search(r"\d+公尺", rem)
            if digit_m:
                age = rem[:digit_m.start()]
                event = rem[digit_m.start():]
            else:
                age = rem
                event = ""
            age = re.sub(r"\s+", "", age)
            event = re.sub(r"\s+", "", event)
            if event == "100公尺":
                event = "100公尺捷式"
            return item, age, event
        return None, None, None

    item, age, event, heat, total_heats = m.groups()
    age = re.sub(r"\s+", "", age)
    event = re.sub(r"\s+", "", event)
    if event == "100公尺":
        event = "100公尺捷式"
    return item, age, event


def lion_convert_tour_data(tour_csv: str) -> pd.DataFrame:
    """
    Read an intermediate CSV containing event title delimiters and convert to structured DataFrame.
    """
    with open(tour_csv, "r", encoding="utf-8") as f:
        tour_data = f.read()

    splitter_pattern = r"(第\s*\d+\s*項[^\n,]+)(?:,+|\n)"
    splits = re.split(splitter_pattern, tour_data)

    if len(splits) < 2:
        return pd.DataFrame()

    df_merge = pd.DataFrame()
    for i in range(1, len(splits), 2):
        title = splits[i].strip()
        table_content = splits[i + 1].strip()

        e_idx, e_level, e_event = lion_parse_event_title(title)
        if not table_content:
            continue

        try:
            df_event = pd.read_csv(StringIO(table_content), header=0, engine="python")
        except Exception:
            continue

        # Clean rows
        if "水道" in df_event.columns and "姓名" in df_event.columns:
            df_event = df_event[df_event["姓名"].notna() & (df_event["姓名"].astype(str).str.strip() != "")]

        df_event["項次"] = int(e_idx) if e_idx and e_idx.isdigit() else e_idx
        df_event["歲級"] = e_level
        df_event["項目"] = e_event

        df_merge = pd.concat([df_merge, df_event], ignore_index=True)

    if df_merge.empty:
        return standardize_result_df(df_merge)
    return standardize_result_df(df_merge, normalize_time=True)
