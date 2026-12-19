"""
Tests for KCSAT crawler module.

These tests use offline fixtures and do not require network calls.

Note: KCSAT is a family of similar sites. This test module focuses on the
Taichung fixtures under test/fixtures/kcsat/.
"""

import sys
import json
from pathlib import Path
import pandas as pd

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from octopus_cli.crawler.kcsat import (
    Competition,
    Level,
    Event,
    Query,
    ResultRow,
    parse_competitions_from_html,
    parse_levels_from_select,
    parse_events_from_select,
    parse_results_table,
    kcsat_convert_to_standard_schema,
)


# Test fixtures directory
FIXTURES_DIR = Path(__file__).parent / "fixtures" / "kcsat"


def load_fixture(filename):
    """Load a JSON fixture file"""
    with open(FIXTURES_DIR / filename, "r", encoding="utf-8") as f:
        return json.load(f)


def load_html_fixture(filename):
    """Load an HTML fixture file"""
    with open(FIXTURES_DIR / filename, "r", encoding="utf-8") as f:
        return f.read()


class TestDataclasses:
    """Test dataclass structures"""

    def test_competition_dataclass(self):
        comp = Competition(id="22", name="113年臺中市市長盃游泳錦標賽")
        assert comp.id == "22"
        assert comp.name == "113年臺中市市長盃游泳錦標賽"

    def test_level_dataclass(self):
        level = Level(id="1", name="國小1-2年級男生組")
        assert level.id == "1"
        assert level.name == "國小1-2年級男生組"

    def test_event_dataclass(self):
        event = Event(id="1", name="50公尺自由式")
        assert event.id == "1"
        assert event.name == "50公尺自由式"

    def test_query_dataclass(self):
        query = Query(
            competition_id="22",
            level_id="1",
            event_id="1",
            ipc_group_id=None
        )
        assert query.competition_id == "22"
        assert query.level_id == "1"
        assert query.event_id == "1"
        assert query.ipc_group_id is None

    def test_result_row_dataclass(self):
        row = ResultRow(
            名次="1",
            歲級="國小5-6年級男生組",
            項目="50公尺自由式",
            姓名="張小明",
            單位名稱="範例140國小",
            比賽成績="00:00:31.54",
            備註="",
            賽事="113年臺中市市長盃游泳錦標賽"
        )
        assert row.名次 == "1"
        assert row.姓名 == "張小明"


class TestParsers:
    """Test parsing functions"""

    def test_parse_competitions_from_html(self):
        html = load_html_fixture("score_search_page.html")
        competitions = parse_competitions_from_html(html)

        assert len(competitions) > 0
        assert all(isinstance(c, Competition) for c in competitions)

        # Check first competition
        first = competitions[0]
        assert first.id == "25"
        assert first.name == "114年臺中市議長盃游泳錦標賽"

    def test_parse_levels_from_select(self):
        fixture = load_fixture("get_game_level_test.json")
        levels = parse_levels_from_select(fixture["select"])

        assert len(levels) == 10
        assert all(isinstance(l, Level) for l in levels)

        # Check specific levels
        assert levels[0].id == "1"
        assert levels[0].name == "國小1-2年級男生組"

        assert levels[5].id == "6"
        assert levels[5].name == "國小5-6年級女生組"

    def test_parse_levels_empty(self):
        html = '<select><option value="0">--請先選擇比賽--</option></select>'
        levels = parse_levels_from_select(html)
        assert len(levels) == 0

    def test_parse_events_from_select(self):
        fixture = load_fixture("get_game_event_test.json")
        events = parse_events_from_select(fixture["select"])

        assert len(events) == 10
        assert all(isinstance(e, Event) for e in events)

        # Check specific events
        assert events[0].id == "1"
        assert events[0].name == "50公尺自由式"

        assert events[2].id == "3"
        assert events[2].name == "200公尺自由式"

    def test_parse_events_empty(self):
        html = '<select><option value="0">--請先選擇比賽與級別--</option></select>'
        events = parse_events_from_select(html)
        assert len(events) == 0

    def test_parse_results_table(self):
        fixture = load_fixture("get_search_result_test.json")
        df = parse_results_table(fixture["table"])

        assert df is not None
        assert len(df) == 8
        assert "名次" in df.columns
        assert "姓名" in df.columns
        assert "單位名稱" in df.columns
        assert "比賽成績" in df.columns

        # Check first row
        assert df.iloc[0]["名次"] == "1"
        assert df.iloc[0]["姓名"] == "張小明"
        assert df.iloc[0]["單位名稱"] == "範例140國小"
        assert df.iloc[0]["比賽成績"] == "00:31.54"

    def test_parse_results_table_empty(self):
        df = parse_results_table("")
        assert df is None

        df = parse_results_table("<table></table>")
        assert df is None


class TestCSVNormalization:
    """Test CSV schema normalization"""

    def test_convert_to_standard_schema(self):
        # Create sample DataFrame
        data = {
            "名次": ["1", "2", "3"],
            "姓名": ["張小明", "李小華", "王大同"],
            "單位名稱": ["範例140國小", "範例146國小", "範例152國小"],
            "比賽成績": ["31.54", "32.18", "1:03.42"],
            "備註": ["", "", "破大會紀錄"]
        }
        df = pd.DataFrame(data)

        result = kcsat_convert_to_standard_schema(
            df,
            level_name="國小5-6年級男生組",
            event_name="50公尺自由式",
            meet_name="113年臺中市市長盃游泳錦標賽"
        )

        # Check columns
        expected_cols = ["名次", "歲級", "項目", "姓名", "單位名稱", "比賽成績", "備註", "賽事", "賽制"]
        assert list(result.columns) == expected_cols

        # Check added columns
        assert all(result["歲級"] == "國小5-6年級男生組")
        assert all(result["項目"] == "50公尺自由式")
        assert all(result["賽事"] == "113年臺中市市長盃游泳錦標賽")

        # Check time standardization
        assert result.iloc[0]["比賽成績"] == "00:00:31.54"
        assert result.iloc[1]["比賽成績"] == "00:00:32.18"
        assert result.iloc[2]["比賽成績"] == "00:01:03.42"

    def test_column_order_matches_existing_csv(self):
        """Ensure column order matches existing CSV files in the repo"""
        data = {
            "名次": ["1"],
            "姓名": ["測試"],
            "單位名稱": ["測試學校"],
            "比賽成績": ["31.54"],
        }
        df = pd.DataFrame(data)

        result = kcsat_convert_to_standard_schema(
            df,
            level_name="國小組",
            event_name="50公尺自由式",
            meet_name="測試比賽"
        )

        # This matches the order in the standard output CSV
        expected_order = ["名次", "歲級", "項目", "姓名", "單位名稱", "比賽成績", "備註", "賽事", "賽制"]
        assert list(result.columns) == expected_order

    def test_level_name_formatting(self):
        """Test that level_name spaces are removed correctly"""
        data = {
            "名次": ["1"],
            "運動員": ["測試"],
            "泳隊名稱": ["測試隊"],
            "比賽成績": ["31.54"],
        }
        df = pd.DataFrame(data)

        # Test with half-width spaces
        result = kcsat_convert_to_standard_schema(
            df.copy(),
            level_name="國小 中年級 女子組",
            event_name="50公尺自由式",
            meet_name="測試比賽"
        )
        assert result.iloc[0]["歲級"] == "國小中年級女子組"

        # Test with full-width spaces (全角空格)
        result = kcsat_convert_to_standard_schema(
            df.copy(),
            level_name="國小　中年級　女子組",
            event_name="50公尺自由式",
            meet_name="測試比賽"
        )
        assert result.iloc[0]["歲級"] == "國小中年級女子組"

    def test_event_name_formatting(self):
        """Test that event_name suffixes are removed correctly"""
        data = {
            "名次": ["1"],
            "運動員": ["測試"],
            "泳隊名稱": ["測試隊"],
            "比賽成績": ["31.54"],
        }
        df = pd.DataFrame(data)

        # Test with suffix "-計時決賽"
        result = kcsat_convert_to_standard_schema(
            df.copy(),
            level_name="國小組",
            event_name="50公尺自由式-計時決賽",
            meet_name="測試比賽"
        )
        assert result.iloc[0]["項目"] == "50公尺自由式"

        # Test with suffix "-預賽"
        result = kcsat_convert_to_standard_schema(
            df.copy(),
            level_name="國小組",
            event_name="100公尺蝶式-預賽",
            meet_name="測試比賽"
        )
        assert result.iloc[0]["項目"] == "100公尺蝶式"

        # Test without suffix (should remain unchanged)
        result = kcsat_convert_to_standard_schema(
            df.copy(),
            level_name="國小組",
            event_name="200公尺混合式",
            meet_name="測試比賽"
        )
        assert result.iloc[0]["項目"] == "200公尺混合式"


def run_tests():
    """Simple test runner that doesn't require pytest"""
    import traceback

    test_classes = [TestDataclasses, TestParsers, TestCSVNormalization]
    passed = 0
    failed = 0
    errors = []

    for test_class in test_classes:
        print(f"\n{test_class.__name__}")
        print("-" * 60)

        instance = test_class()
        test_methods = [m for m in dir(instance) if m.startswith("test_")]

        for method_name in test_methods:
            try:
                method = getattr(instance, method_name)
                method()
                print(f"  ✓ {method_name}")
                passed += 1
            except AssertionError as e:
                print(f"  ✗ {method_name}: {e}")
                failed += 1
                errors.append((test_class.__name__, method_name, e))
            except Exception as e:
                print(f"  ✗ {method_name}: ERROR: {e}")
                failed += 1
                errors.append((test_class.__name__, method_name, e))
                traceback.print_exc()

    print(f"\n{'=' * 60}")
    print(f"Test Results: {passed} passed, {failed} failed")
    print(f"{'=' * 60}")

    if errors:
        print("\nFailures:")
        for class_name, method_name, error in errors:
            print(f"  {class_name}.{method_name}: {error}")

    return failed == 0


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
