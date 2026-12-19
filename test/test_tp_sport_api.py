"""Tests for TP-SPORT typed API (fixture-first, offline).

These tests validate:
- TP-SPORT Report_Score parser against a saved HTML fixture
- TP-SPORT handler fixture resolution (no network)
- Second-level normalization to the stable 8-column schema
"""

import sys
from pathlib import Path

import pandas as pd

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from octopus_cli.crawler.tp_sport_api import (
    TPSportAPIHandler,
    TP_SPORT_STANDARD_RESULT_COLUMNS,
    tpsport_results_to_standard_schema,
)


FIXTURES_DIR = Path(__file__).parent / "fixtures" / "tp_sport"


def test_report_score_page_parser_fixture_first():
    handler = TPSportAPIHandler(
        game_data_url="https://sport-tp.utk.com.tw/113/public/race/game_data.aspx",
        fixture_dir=str(FIXTURES_DIR),
    )

    report = handler.fetch_report_score_page(
        "https://sport-tp.utk.com.tw/113/public/race/Report_Score.aspx?id=164"
    )
    df = report.get_dataframe()

    # Raw/source columns (keep legacy behavior)
    for col in ["單位名稱", "姓名", "比賽成績", "名次", "備註", "項次", "歲級", "項目"]:
        assert col in df.columns

    assert len(df) > 0


def test_standard_schema_conversion_contract():
    handler = TPSportAPIHandler(
        game_data_url="https://sport-tp.utk.com.tw/113/public/race/game_data.aspx",
        fixture_dir=str(FIXTURES_DIR),
    )

    report = handler.fetch_report_score_page(
        "https://sport-tp.utk.com.tw/113/public/race/Report_Score.aspx?id=164"
    )
    raw_df = report.get_dataframe()

    standard_df = tpsport_results_to_standard_schema(raw_df, tournament_name="113北市中運")

    assert list(standard_df.columns) == TP_SPORT_STANDARD_RESULT_COLUMNS
    assert len(standard_df.columns) == 9
    assert (standard_df["賽事"] == "113北市中運").all()

    # Ensure deterministic empty handling
    assert isinstance(standard_df, pd.DataFrame)
    assert standard_df.fillna("").equals(standard_df)


def test_tpsport_results_to_standard_schema_name_parsing():
    # Setup sample data with variations of names
    data = {
        "名次": ["1", "2", "3", "4"],
        "單位名稱": ["Team A", "Team B", "Team C", "Team D"],
        "姓名": [
            "1001　陳小明",  # ID + Double space + Name
            "1002陳大明",   # ID + Name
            "1003 Test Name", # ID + Space + Name
            "NoIDOnlyName"    # No ID
        ],
        "比賽成績": ["10.00", "11.00", "12.00", "13.00"],
        "備註": ["", "", "", ""]
    }
    df_raw = pd.DataFrame(data)
    
    # Default output matches unified 9-column schema without id
    df_default = tpsport_results_to_standard_schema(df_raw, tournament_name="Test Tournament")
    assert list(df_default.columns) == TP_SPORT_STANDARD_RESULT_COLUMNS
    assert df_default.iloc[0]["姓名"] == "陳小明"

    # Optional include_id=True retains parsed 4-digit athlete id
    df_standard = tpsport_results_to_standard_schema(
        df_raw, tournament_name="Test Tournament", include_id=True
    )
    assert "id" in df_standard.columns
    
    # Check values
    assert df_standard.iloc[0]["id"] == "1001"
    assert df_standard.iloc[0]["姓名"] == "陳小明"
    
    assert df_standard.iloc[1]["id"] == "1002"
    assert df_standard.iloc[1]["姓名"] == "陳大明"
    
    assert df_standard.iloc[2]["id"] == "1003"
    assert df_standard.iloc[2]["姓名"] == "Test Name" # Stripped during split
    
    assert df_standard.iloc[3]["id"] == ""
    assert df_standard.iloc[3]["姓名"] == "NoIDOnlyName"
