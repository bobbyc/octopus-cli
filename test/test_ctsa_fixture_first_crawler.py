import sys
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from octopus_cli.crawler.ctsa import ctsa_soup_parse_meet_events_table, ctsa_soup_parse_meets
from octopus_cli.crawler.ctsa_api import CTSAAPIHandler, CTSA_STANDARD_RESULT_COLUMNS, ctsa_results_to_standard_schema
from octopus_cli.crawler.ctsa_report_page import CTSAReportScorePage


def test_ctsa_game_data_fixture_parses_tournaments_and_events_table():
    fixture_path = Path(__file__).parent / "fixtures" / "ctsa" / "game_data_initial.html"
    html = fixture_path.read_text(encoding="utf-8")
    soup = BeautifulSoup(html, "lxml")

    meets = ctsa_soup_parse_meets(soup)
    assert "108" in meets

    df = ctsa_soup_parse_meet_events_table(soup)
    assert not df.empty
    assert "競賽項目url" in df.columns
    assert "成績報告" in df.columns

    # URLs should be absolute
    assert str(df.loc[0, "競賽項目url"]).startswith("https://")
    assert str(df.loc[0, "成績報告"]).startswith("https://")


def test_ctsa_api_handler_uses_fixtures_offline():
    fixture_dir = Path(__file__).parent / "fixtures" / "ctsa"
    handler = CTSAAPIHandler(fixture_dir=str(fixture_dir), cache_dir=None)

    meets = handler.get_meets()
    ids = {t.id for t in meets}
    assert "108" in ids


def test_ctsa_second_level_normalization_schema_is_stable():
    report_fixture = Path(__file__).parent / "fixtures" / "ctsa" / "report_score_id_2870.html"
    report = CTSAReportScorePage.from_file(str(report_fixture)).parse()

    raw_df = report.get_dataframe()
    assert isinstance(raw_df, pd.DataFrame)
    assert len(raw_df) > 0

    std_df = ctsa_results_to_standard_schema(raw_df, meet_name="fixture_meet")
    assert list(std_df.columns) == CTSA_STANDARD_RESULT_COLUMNS
    assert len(std_df) == len(raw_df)
