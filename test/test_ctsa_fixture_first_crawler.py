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


def test_ctsa_year_urls_and_handler_inference():
    from octopus_cli.crawler.ctsa_api import (
        ctsa_best_record_url,
        ctsa_game_data_url,
        ctsa_practice_url,
        ctsa_team_inquiry_url,
    )

    assert ctsa_practice_url(year=115) == "https://ctsa.utk.com.tw/CTSA_115/practice.aspx"
    assert ctsa_best_record_url(year="CTSA_115") == "https://ctsa.utk.com.tw/CTSA_115/public/race/best_record.aspx"
    assert ctsa_team_inquiry_url(activity_id="180", year=115) == "https://ctsa.utk.com.tw/CTSA_115/public/race/default.aspx?Activity_ID=180"

    handler = CTSAAPIHandler(game_data_url=ctsa_game_data_url(year=115))
    assert handler.year == "115"
    assert handler.practice_url == "https://ctsa.utk.com.tw/CTSA_115/practice.aspx"
    assert handler.best_record_url == "https://ctsa.utk.com.tw/CTSA_115/public/race/best_record.aspx"
    assert handler.cache_dir is None


def test_combine_from_origin_sorts_numerically_and_reads_bom(tmp_path):
    import json
    from octopus_cli.crawler.ctsa_api import combine_from_origin

    for event_idx, time_val in [("10", "01:10.00"), ("2", "00:30.50")]:
        ev_dir = tmp_path / "Meet_180" / "Group" / f"Event_{event_idx}"
        ev_dir.mkdir(parents=True)
        (ev_dir / "metadata.json").write_text(
            json.dumps({"event_index": event_idx, "meet_name": "115範例賽"}, ensure_ascii=False),
            encoding="utf-8",
        )
        pd.DataFrame(
            {
                "名次": ["1"],
                "歲級": ["10歲級"],
                "項目": [f"項目{event_idx}"],
                "姓名": ["王範例"],
                "單位名稱": ["範例國小"],
                "比賽成績": [time_val],
                "備註": [""],
                "賽制": ["決賽"],
            }
        ).to_csv(ev_dir / "results.csv", index=False, encoding="utf-8-sig")

    combined = combine_from_origin(tmp_path)
    assert list(combined["項目"]) == ["項目2", "項目10"]
    assert list(combined["比賽成績"]) == ["00:00:30.50", "00:01:10.00"]
