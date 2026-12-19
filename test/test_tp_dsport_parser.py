"""Offline tests for TP DSport (dsport.tp.edu.tw) crawler.

These tests use fixtures under test/fixtures/tp_dsport and do not require network.
"""

import sys
import json
from pathlib import Path

import pandas as pd

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from octopus_cli.crawler.tp import (
    Competition,
    Level,
    Event,
    Query,
    TPDSportAPIHander,
    tp_convert_json_to_dataframe,
    tp_convert_scoreview_to_dataframe,
    tp_convert_to_standard_schema,
)


FIXTURES_DIR = Path(__file__).parent / "fixtures" / "tp_dsport"


def load_json(filename: str):
    return json.loads((FIXTURES_DIR / filename).read_text(encoding="utf-8"))


class TestTPDSportDataclasses:
    def test_dataclasses(self):
        comp = Competition(id="114-1", name="114北市小東區", year=114, area_id="1")
        level = Level(id="M", name="男子組")
        event = Event(id="item9", name="200公尺自由式", tm_id="M")
        query = Query(competition=comp, level_id=level.id, event_id=event.id)

        assert comp.year == 114
        assert comp.area_id == "1"
        assert level.id == "M"
        assert event.id == "item9"
        assert query.competition.name == "114北市小東區"


class TestTPDSportParsers:
    def test_scoreview_to_standard_schema(self):
        raw = load_json("scoreview_area_1_tm_M_item_item9.json")
        df = tp_convert_scoreview_to_dataframe(raw)
        assert not df.empty

        out = tp_convert_to_standard_schema(
            df,
            level_name="男子組",
            event_name="200公尺自由式",
            competition_name="114北市小東區",
        )

        expected_cols = ["名次", "歲級", "項目", "姓名", "單位名稱", "比賽成績", "備註", "賽事", "賽制"]
        assert list(out.columns) == expected_cols
        assert len(out) >= 3

        # Spot-check time standardized (HH:MM:SS.ss)
        assert isinstance(out.iloc[0]["比賽成績"], str)
        assert out.iloc[0]["比賽成績"].count(":") == 2

    def test_history_to_standard_schema_preserves_event(self):
        raw = load_json("sctablelist_year_114_area_1_tm_M.json")
        df = tp_convert_json_to_dataframe(raw)
        assert not df.empty

        out = tp_convert_to_standard_schema(
            df,
            level_name="男子組",
            event_name="",
            competition_name="114北市小東區",
        )

        expected_cols = ["名次", "歲級", "項目", "姓名", "單位名稱", "比賽成績", "備註", "賽事", "賽制"]
        assert list(out.columns) == expected_cols
        # History JSON includes 項目 already; ensure it is not clobbered.
        assert out["項目"].astype(str).str.strip().ne("").any()


class TestTPDSportHandlerOffline:
    def test_get_events(self):
        h = TPDSportAPIHander(114, "1", fixture_dir=str(FIXTURES_DIR))
        events = h.get_events()
        assert len(events) > 0
        assert any(e.id == "item9" and e.tm_id == "M" for e in events)

    def test_get_results_offline(self):
        h = TPDSportAPIHander(114, "1", fixture_dir=str(FIXTURES_DIR))
        out = h.get_results("M", "item9")

        expected_cols = ["名次", "歲級", "項目", "姓名", "單位名稱", "比賽成績", "備註", "賽事", "賽制"]
        assert list(out.columns) == expected_cols
        assert len(out) >= 3

        assert out.iloc[0]["比賽成績"].count(":") == 2
        assert (out["賽事"] == "114北市小東區").all()
        assert (out["歲級"] == "男子組").all()
        assert (out["項目"] == "200公尺自由式").all()


if __name__ == "__main__":
    # Simple direct run support (no pytest required)
    t = TestTPDSportDataclasses()
    t.test_dataclasses()

    t2 = TestTPDSportParsers()
    t2.test_scoreview_to_standard_schema()

    t3 = TestTPDSportHandlerOffline()
    t3.test_get_events()
    t3.test_get_results_offline()

    print("OK")
