"""Tests for KCSAT Kaohsiung (kcsat-kaohsiung) fixtures.

These tests are fully offline and validate that the shared KCSAT parsers work
against Kaohsiung fixtures captured from https://swim.kcsat.org/score_search.
"""

import sys
import json
from pathlib import Path

import pandas as pd

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from octopus_cli.crawler.kcsat import (
    parse_competitions_from_html,
    parse_levels_from_select,
    parse_events_from_select,
    parse_results_from_html,
    kcsat_convert_to_standard_schema,
)


FIXTURES_DIR = Path(__file__).parent / "fixtures" / "kcsat_kaohsiung"


def load_json(filename: str) -> dict:
    return json.loads((FIXTURES_DIR / filename).read_text(encoding="utf-8"))


def load_text(filename: str) -> str:
    return (FIXTURES_DIR / filename).read_text(encoding="utf-8")


class TestKCSATKaohsiungParsers:
    def test_parse_competitions_from_html(self):
        html = load_text("score_search_page.html")
        competitions = parse_competitions_from_html(html)

        assert len(competitions) > 0
        assert any(c.id == "26" for c in competitions)

    def test_parse_levels_from_select(self):
        levels_json = load_json("get_game_level_competition_26.json")
        levels = parse_levels_from_select(levels_json.get("select", ""))

        assert len(levels) > 0
        assert any(l.id == "17" for l in levels)

    def test_parse_events_from_select(self):
        events_json = load_json("get_game_event_competition_26_level_17.json")
        events = parse_events_from_select(events_json.get("select", ""))

        assert len(events) > 0
        assert any(e.id == "2354" for e in events)

    def test_parse_results_from_html_and_normalize_schema(self):
        meta = load_json("fixture_meta.json")
        competition_id = meta["competition_id"]
        level_id = meta["level_id"]
        event_id = meta["event_id"]

        score_html = load_text("score_search_page.html")
        competitions = parse_competitions_from_html(score_html)
        comp = next(c for c in competitions if c.id == competition_id)

        levels_json = load_json(f"get_game_level_competition_{competition_id}.json")
        levels = parse_levels_from_select(levels_json.get("select", ""))
        level = next(l for l in levels if l.id == level_id)

        events_json = load_json(f"get_game_event_competition_{competition_id}_level_{level_id}.json")
        events = parse_events_from_select(events_json.get("select", ""))
        event = next(e for e in events if e.id == event_id)

        results_html = load_text(
            f"get_search_result_competition_{competition_id}_level_{level_id}_event_{event_id}.html"
        )
        raw_df = parse_results_from_html(results_html)

        assert raw_df is not None
        assert not raw_df.empty
        assert list(raw_df.columns) == ["名次", "比賽成績", "運動員", "泳隊名稱", "備註"]

        out_df = kcsat_convert_to_standard_schema(
            raw_df,
            level_name=level.name,
            event_name=event.name,
            meet_name=comp.name,
        )

        expected_cols = ["名次", "歲級", "項目", "姓名", "單位名稱", "比賽成績", "備註", "賽事", "賽制"]
        assert list(out_df.columns) == expected_cols
        assert len(out_df) > 0

        # Spot-check time format is standardized (HH:MM:SS.ss)
        assert isinstance(out_df.iloc[0]["比賽成績"], str)
        assert out_df.iloc[0]["比賽成績"].count(":") == 2


if __name__ == "__main__":
    # Simple direct run support (no pytest required)
    t = TestKCSATKaohsiungParsers()
    t.test_parse_competitions_from_html()
    t.test_parse_levels_from_select()
    t.test_parse_events_from_select()
    t.test_parse_results_from_html_and_normalize_schema()
    print("OK")
