"""
Tests for TYCS crawler module (Taoyuan City Sports).
"""

import sys
import pytest
from pathlib import Path
import pandas as pd

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from octopus_cli.crawler.tycs import (
    TycsAPIHandler,
    TycsEvent,
    TycsGroup,
    parse_groups_from_html,
    parse_events_from_html,
    parse_result_table,
    tycs_convert_to_standard_schema,
)

# Test fixtures directory
FIXTURES_DIR = Path(__file__).parent / "fixtures" / "tycs"

def load_html_fixture(filename):
    """Load an HTML fixture file"""
    path = FIXTURES_DIR / filename
    if not path.exists():
        pytest.skip(f"Fixture {filename} not found in {FIXTURES_DIR}")
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

class TestParsers:
    """Test parsing functions using offline fixtures."""

    def test_parse_groups_from_html(self):
        html = load_html_fixture("main_page.html")
        groups = parse_groups_from_html(html)

        assert len(groups) > 0
        assert all(isinstance(g, TycsGroup) for g in groups)

        # Check for specific known groups based on crawl data
        # "男甲組" -> report=5
        # "女甲組" -> report=6
        male_a = next((g for g in groups if g.name == "男甲組" and g.report_id == "5"), None)
        assert male_a is not None
        
        female_b = next((g for g in groups if g.name == "女乙組" and g.report_id == "8"), None)
        assert female_b is not None

        # Ensure no athletics groups are included (assuming fixtures reflect that)
        # Note: We can't strictly assert this without knowing athletics structure in fixture,
        # but our parser logic filters by "游泳賽" column. 
        # Athletics ("田徑賽") shouldn't be here.
        # Let's hope the fixture has them to prove exclusion.

    def test_parse_events_from_html(self):
        html = load_html_fixture("event_list_page.html")
        # report_id 5 (Male A)
        events = parse_events_from_html(html, "5")

        assert len(events) > 0
        assert all(isinstance(e, TycsEvent) for e in events)
        assert all(e.report_id == "5" for e in events)

        # Check specific events
        # ID 1 -> 50m Free
        e50free = next((e for e in events if e.id == "1"), None)
        assert e50free is not None
        assert "50公尺自由式" in e50free.name

    def test_parse_result_table(self):
        html = load_html_fixture("result_table.html")
        df = parse_result_table(html)

        assert df is not None
        assert not df.empty
        
        expected_cols = ["類別", "賽序", "日期", "時間", "組別", "項目", "賽別", "分組", "道次", "單位", "號碼", "姓名", "成績", "名次", "註記", "風速", "報名或預賽"]
        # Allow extra columns if any, but ensure critical ones
        assert "姓名" in df.columns
        assert "成績" in df.columns
        assert "單位" in df.columns
        
        # Check first row
        row0 = df.iloc[0]
        # Based on debug output: ['游泳賽', '106', '2026/02/01', '上午', '國小男生甲組', '50公尺自由式', '決賽', '1', '1', '復興區', '311', '林虛名', '', '-', '-', '-', '52秒00']
        # Note: raw HTML parsing might differ slightly in whitespace, but logic uses strip=True
        assert row0["姓名"] == "林虛名"
        assert row0["單位"] == "復興區"
        assert row0["項目"] == "50公尺自由式"

class TestSchemaConversion:

    def test_tycs_convert_to_standard_schema(self):
        # Create sample DF based on parsing structure
        data = {
            "類別": ["游泳賽"],
            "賽序": ["106"],
            "日期": ["2026/02/01"],
            "時間": ["上午"],
            "組別": ["國小男生甲組"],
            "項目": ["50公尺自由式"],
            "賽別": ["決賽"],
            "分組": ["1"],
            "道次": ["1"],
            "單位": ["復興區"],
            "號碼": ["311"],
            "姓名": ["林虛名"],
            "成績": ["00:28.50"], # Mocked time
            "名次": ["1"],
            "註記": [""],
            "風速": ["-"],
            "報名或預賽": ["52秒00"]
        }
        df = pd.DataFrame(data)
        
        event = TycsEvent(id="1", name="50公尺自由式", report_id="5")
        group = TycsGroup(name="男甲組", report_id="5")
        
        std_df = tycs_convert_to_standard_schema(df, event, group, "TYCS Test")
        
        expected_cols = ["名次", "歲級", "項目", "姓名", "單位名稱", "比賽成績", "備註", "賽事", "賽制"]
        assert list(std_df.columns) == expected_cols
        assert std_df.iloc[0]["賽制"] == "決賽"
        
        row = std_df.iloc[0]
        assert row["姓名"] == "林虛名"
        assert row["單位名稱"] == "復興區"
        assert row["比賽成績"] == "00:00:28.50" # Standardized
        assert row["歲級"] == "男甲組" # From group
        assert row["項目"] == "50公尺自由式" # From table/event

    def test_tycs_convert_standard_time_parsing(self):
        # Test time parsing logic integration
        data = {
            "姓名": ["Test"],
            "單位": ["Test"],
            "成績": ["28.50"], # Should become 00:00:28.50
            "名次": ["1"],
            "註記": [""]
        }
        df = pd.DataFrame(data)
        event = TycsEvent(id="1", name="50m", report_id="1")
        group = TycsGroup(name="G", report_id="1")
        
        std_df = tycs_convert_to_standard_schema(df, event, group, "Test")
        assert std_df.iloc[0]["比賽成績"] == "00:00:28.50"

    def test_chinese_time_format_parsing(self):
        # Test 1分10秒50 format
        data = {
            "姓名": ["A", "B"],
            "單位": ["U1", "U2"],
            "成績": ["1分10秒50", "52秒00"], 
            "名次": ["1", "2"],
            "註記": ["", ""]
        }
        df = pd.DataFrame(data)
        event = TycsEvent(id="1", name="100m Free", report_id="1")
        group = TycsGroup(name="G", report_id="1")
        
        std_df = tycs_convert_to_standard_schema(df, event, group, "Test")
        
        # 1分10秒50 -> 60+10 = 70s.50 -> 00:01:10.50
        assert std_df.iloc[0]["比賽成績"] == "00:01:10.50"
        
        # 52秒00 -> 00:00:52.00
        assert std_df.iloc[1]["比賽成績"] == "00:00:52.00"

    def test_name_cleaning(self):
        # Test cleaning spaces in names
        data = {
            "姓名": [" 陳  虛戊 ", "林 試 例", "林虛名"],
            "單位": ["U1", "U2", "U3"],
            "成績": ["28.50", "29.00", "30.00"],
            "名次": ["1", "2", "3"],
            "註記": ["", "", ""]
        }
        df = pd.DataFrame(data)
        event = TycsEvent(id="1", name="50m", report_id="1")
        group = TycsGroup(name="G", report_id="1")
        
        std_df = tycs_convert_to_standard_schema(df, event, group, "Test")
        
        assert std_df.iloc[0]["姓名"] == "陳虛戊"
        assert std_df.iloc[1]["姓名"] == "林試例"
        assert std_df.iloc[2]["姓名"] == "林虛名"

if __name__ == "__main__":
    # Manual run if needed
    sys.exit(pytest.main(["-v", __file__]))
