"""test/crawler/test_tsa_offline.py

Offline unit tests for Tainan Swimming Association crawler.
Uses HTML fixtures to test parsing logic without network access.
"""

import os
import pytest
import pandas as pd
from pathlib import Path

from octopus_cli.crawler.tsa import (
    parse_competitions_from_html,
    parse_events_from_select,
    parse_results_from_html,
    Event
)

# Define fixture path relative to this test file
FIXTURE_DIR = Path(__file__).parent.parent / "fixtures" / "tsa"

@pytest.fixture
def score_search_html():
    with open(FIXTURE_DIR / "score_search.html", "r", encoding="utf-8") as f:
        return f.read()

@pytest.fixture
def competition_detail_html():
    with open(FIXTURE_DIR / "competition_detail.html", "r", encoding="utf-8") as f:
        return f.read()

@pytest.fixture
def result_list_html():
    with open(FIXTURE_DIR / "result_list.html", "r", encoding="utf-8") as f:
        return f.read()


def test_parse_competitions(score_search_html):
    """Test parsing competition list from history page."""
    competitions = parse_competitions_from_html(score_search_html)
    
    assert len(competitions) > 0
    
    # Check "114年臺南市市長盃短水道游泳錦標賽"
    # Note: Using the specific values found in my earlier inspection
    target = next((c for c in competitions if "114年臺南市市長盃短水道游泳錦標賽" in c.name), None)
    assert target is not None
    assert target.id == "59"
    
    # Check another one
    target2 = next((c for c in competitions if "113年臺南市中小學游泳錦標賽" in c.name), None)
    assert target2 is not None
    assert target2.id == "53"


def test_parse_events(competition_detail_html):
    """Test parsing events from competition detail page."""
    events = parse_events_from_select(competition_detail_html)
    
    assert len(events) > 0
    
    # Check parsing of "1-國小低年級女子組 200公尺混合式"
    # Value: 3595
    event = next((e for e in events if e.id == "3595"), None)
    assert event is not None
    assert event.order_id == 1
    assert event.level_name == "國小低年級女子組"
    assert event.name == "200公尺混合式"
    
    # Check "18-國中男子組 50公尺自由式"
    # Value: 3689
    event2 = next((e for e in events if e.id == "3689"), None)
    assert event2 is not None
    assert event2.order_id == 18
    assert event2.level_name == "國中男子組"
    assert event2.name == "50公尺自由式"


def test_parse_results(result_list_html):
    """Test parsing results table from result page."""
    df = parse_results_from_html(result_list_html)
    
    assert df is not None
    assert not df.empty
    
    # Check columns
    expected_cols = ["單位", "姓名", "組別/水道", "名次", "比賽成績", "備註"]
    for col in expected_cols:
        assert col in df.columns
        
    # Check first row (from inspection)
    # 範例194國小	林例例	第 1 組 / 第 4 水道	1	03:33.65	破大會紀錄
    first_row = df.iloc[0]
    assert first_row["單位"] == "範例194國小"
    assert "林例例" in first_row["姓名"]
    assert first_row["名次"] == "1"
    assert first_row["比賽成績"] == "03:33.65"
    assert first_row["備註"] == "破大會紀錄"
    
    # Check row count
    # There were "3 人報名參賽" in the file
    assert len(df) == 3


def test_standardize_results_invalid_time():
    """Test standardized results handling of invalid time '99:99.99'."""
    from octopus_cli.crawler.tsa import TSAAPIHandler, Competition, Event
    import pandas as pd
    
    # Mock data
    handler = TSAAPIHandler()
    competition = Competition(id="1", name="Test Comp")
    event = Event(id="1", name="50M Free", level_name="Open", order_id=1)
    
    data = {
        "單位": ["A", "B"],
        "姓名": ["User1", "User2"],
        "組別/水道": ["1/1", "1/2"],
        "名次": ["1", "2"],
        "比賽成績": ["00:25.00", "99:99.99"],
        "備註": ["", ""]
    }
    raw_df = pd.DataFrame(data)
    
    # helper method is internal, but accessible
    std_df = handler._standardize_results(raw_df, competition, event)
    
    # Check that 99:99.99 became empty string (or standardized empty format)
    # The normalizer might produce a specific empty value, usually "" or similar.
    # We check row 1 (User2)
    assert std_df.iloc[1]["比賽成績"] == ""
    assert std_df.iloc[0]["比賽成績"] == "00:00:25.00"


def test_parse_results_medley_names():
    """Test parsing of names with <br> tags (medley relay)."""
    html = """
    <table>
        <tr>
            <td>單位</td><td>姓名</td><td>組別/水道</td><td>名次</td><td>比賽成績</td><td>備註</td>
        </tr>
        <tr>
            <td>Test Unit</td>
            <td>Name1<br>Name2<br>Name3<br>Name4</td>
            <td>1/1</td>
            <td>1</td>
            <td>01:00.00</td>
            <td></td>
        </tr>
    </table>
    """
    
    from octopus_cli.crawler.tsa import parse_results_from_html
    
    df = parse_results_from_html(html)
    assert df is not None
    assert len(df) == 1
    
    name = df.iloc[0]["姓名"]
    # Expect <br> to be replaced by space
    assert name == "Name1 Name2 Name3 Name4"


def test_parse_total_pages():
    """Test parsing of total pages from JumpMenu."""
    html = """
    <select name="JumpMenu" id="JumpMenu">
        <option selected value="1">跳頁選單</option>
        <option value="1">第 1 頁</option>
        <option value="2">第 2 頁</option>
        <option value="3">第 3 頁</option>
    </select>
    """
    
    from octopus_cli.crawler.tsa import parse_total_pages_from_html
    
    assert parse_total_pages_from_html(html) == 3
    
    # Test single page (no JumpMenu or only 1 option)
    html_single = "<div>No JumpMenu</div>"
    assert parse_total_pages_from_html(html_single) == 1


def test_standardize_results_overflow_seconds():
    """Test standardized results handling of overflow seconds '06:65.17'."""
    from octopus_cli.crawler.tsa import TSAAPIHandler, Competition, Event
    import pandas as pd
    
    # Mock data
    handler = TSAAPIHandler()
    competition = Competition(id="1", name="Test Comp")
    event = Event(id="1", name="50M Free", level_name="Open", order_id=1)
    
    data = {
        "單位": ["A"],
        "姓名": ["User1"],
        "組別/水道": ["1/1"],
        "名次": ["1"],
        "比賽成績": ["06:65.17"],
        "備註": [""]
    }
    raw_df = pd.DataFrame(data)
    
    # This should handle 06:65.17 gracefully (either parse it as 00:07:05.17 or keep original without error)
    # If we implement overflow handling: 6m 65.17s = 7m 05.17s -> 00:07:05.17
    # If we just suppress error: 06:65.17
    std_df = handler._standardize_results(raw_df, competition, event)
    
    # For now, let's assert we want it to be standardized if possible, or at least not raise/print error.
    # checking current behavior: prints error and returns original
    # We want to change behavior to fix it.
    
    # Valid robust parsing expectation:
    assert std_df.iloc[0]["比賽成績"] == "00:07:05.17"
