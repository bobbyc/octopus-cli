import pytest
import pandas as pd
from octopus_cli.crawler.xports import XportsCrawler, XportsResult
from octopus_cli.crawler.time import df_standardize_time_record

# 2025 Format Sample (Space in Section Header, Item Header Present)
CSV_2025 = """
第2項 學齡前男子組25公尺蝶式 大會紀錄: 23.58
姓名,單位,項目,歲級,比賽成績,名次,備註
黃測辛,範例少年隊,25公尺蝶式,學齡前男子組,00:21.16,第一名,破大會
"""

# 2024 Format Sample (No Space in Section Header, No Item Header, Relay Schema)
# Note: 2024 individual events also look like this, just with Name column.
CSV_2024_INDIVIDUAL = """
第2項學齡前男子組25公尺蝶式 大會紀錄:23.58,,,,,,,,,,,
姓名,單位,報名成績,歲級,比賽成績,名次,備註,,,,,
張測庚,XPORTS-北大,99:99.99,學齡前組,00:36.08,1,,,,,,
"""

# Relay Sample
CSV_RELAY = """
第52項 低年級男子組4*50公尺混合式接力   大會紀錄: 02:50.47,,,,,,,,
單位,,項目,歲級,比賽成績,名次,備註,,
王測丙、李測丁、陳測戊、林測己,範例游泳隊Ａ隊,4*50公尺混合式接力,低年級男子組,03:41.96,第一名,,,
"""

@pytest.fixture
def crawler():
    return XportsCrawler(spreadsheet_id="dummy_id")

def test_parse_2025_format(crawler):
    results = crawler.parse_csv_content(CSV_2025, "TestSheet")
    assert len(results) == 1
    r = results[0]
    assert r.event_id == "第2項"
    assert r.event_name == "25公尺蝶式"
    assert r.swimmer_name == "黃測辛"
    assert r.rank == "1" # Should be converted
    assert r.record_info == "大會紀錄:23.58"

def test_parse_2024_format(crawler):
    # This tests the "No Space" regex fix
    results = crawler.parse_csv_content(CSV_2024_INDIVIDUAL, "TestSheet")
    assert len(results) == 1
    r = results[0]
    assert r.event_id == "第2項"
    # In 2024, '項目' column is missing, so event_name comes from section header string "學齡前男子組25公尺蝶式"
    # or the parser logic. Let's inspect what the implementation currently does.
    # It extracts "學齡前男子組25公尺蝶式" as event_name from header.
    assert "25公尺蝶式" in r.event_name 
    assert r.swimmer_name == "張測庚"
    assert r.rank == "1" # Already 1
    assert r.record_info == "大會紀錄:23.58"

def test_parse_relay_format(crawler):
    results = crawler.parse_csv_content(CSV_RELAY, "4x50混接")
    assert len(results) == 1
    r = results[0]
    assert r.swimmer_name == "王測丙、李測丁、陳測戊、林測己"
    assert r.team_name == "範例游泳隊Ａ隊"
    assert r.event_name == "4*50公尺混合式接力"

def test_xports_time_standardization():
    # Test cases from XPORTS data
    data = [
        {"result_time": "00:36.08"}, # Already standardized-ish
        {"result_time": "36.08"},    # Short format
        {"result_time": "1:02.15"},  # Minutes
        {"result_time": ""},
        {"result_time": "DNS"}
    ]
    df = pd.DataFrame(data)
    df = df_standardize_time_record(df, column_name="result_time")
    
    # Check conversions
    # Note: convert_time_string logic handles various formats.
    # 00:36.08 -> 00:00:36.08 (if HH:MM:SS.ss) or 00:36:00.80? 
    # Let's check what convert_time_string actually does for these inputs.
    # It attempts to match MM:SS.ss or SS.ss.
    
    # 00:36.08 matches MM:SS.ss -> HH:MM:SS.ss -> 00:00:36.08
    assert df.loc[0, "result_time"] == "00:00:36.08"
    
    # 36.08 matches SS.ss -> HH:MM:SS.ss -> 00:00:36.08
    assert df.loc[1, "result_time"] == "00:00:36.08"
    
    # 1:02.15 matches MM:SS.ss -> 00:01:02.15
    assert df.loc[2, "result_time"] == "00:01:02.15"
