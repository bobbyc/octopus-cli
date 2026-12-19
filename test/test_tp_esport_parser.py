"""Offline tests for TP ESport (esport.tp.edu.tw) crawler.

These tests use fixtures under test/fixtures/tp_esport and do not require network.
"""

import sys
import json
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from octopus_cli.crawler.tp import (
    Competition,
    Level,
    Event,
    Query,
    TPESportAPIHander,
    tp_convert_json_to_dataframe,
    tp_convert_scoreview_to_dataframe,
    tp_convert_to_standard_schema,
)


FIXTURES_DIR = Path(__file__).parent / "fixtures" / "tp_esport"


def load_json(filename: str):
    return json.loads((FIXTURES_DIR / filename).read_text(encoding="utf-8"))


class TestTPESportDataclasses:
    def test_dataclasses(self):
        comp = Competition(id="113", name="113北市小", year=113, area_id=None)
        level = Level(id="M", name="男子組")
        event = Event(id="item9", name="200公尺自由式", tm_id="M")
        query = Query(competition=comp, level_id=level.id, event_id=event.id)

        assert comp.year == 113
        assert comp.area_id is None
        assert level.name == "男子組"
        assert event.name == "200公尺自由式"
        assert query.event_id == "item9"


class TestTPESportParsers:
    def test_scoreview_to_standard_schema(self):
        raw = load_json("scoreview_tm_M_item_item9.json")
        df = tp_convert_scoreview_to_dataframe(raw)
        assert not df.empty

        out = tp_convert_to_standard_schema(
            df,
            level_name="男子組",
            event_name="200公尺自由式",
            competition_name="113北市小",
        )

        expected_cols = ["名次", "歲級", "項目", "姓名", "單位名稱", "比賽成績", "備註", "賽事", "賽制"]
        assert list(out.columns) == expected_cols
        assert len(out) >= 3

        assert out.iloc[0]["比賽成績"].count(":") == 2

    def test_history_to_standard_schema_preserves_event(self):
        raw = load_json("sctablelist_year_113_tm_M.json")
        df = tp_convert_json_to_dataframe(raw)
        assert not df.empty

        out = tp_convert_to_standard_schema(
            df,
            level_name="男子組",
            event_name="",
            competition_name="113北市小",
        )

        expected_cols = ["名次", "歲級", "項目", "姓名", "單位名稱", "比賽成績", "備註", "賽事", "賽制"]
        assert list(out.columns) == expected_cols
        assert out["項目"].astype(str).str.strip().ne("").any()


class TestTPESportHandlerOffline:
    def test_get_events(self):
        h = TPESportAPIHander(113, fixture_dir=str(FIXTURES_DIR))
        events = h.get_events()
        assert len(events) > 0
        assert any(e.id == "item9" and e.tm_id == "M" for e in events)

    def test_get_results_offline(self):
        h = TPESportAPIHander(113, fixture_dir=str(FIXTURES_DIR))
        out = h.get_results("M", "item9")

        expected_cols = ["名次", "歲級", "項目", "姓名", "單位名稱", "比賽成績", "備註", "賽事", "賽制"]
        assert list(out.columns) == expected_cols
        assert len(out) >= 3

        assert out.iloc[0]["比賽成績"].count(":") == 2
        assert (out["賽事"] == "113北市小").all()
        assert (out["歲級"] == "男子組").all()
        assert (out["項目"] == "200公尺自由式").all()


if __name__ == "__main__":
    t = TestTPESportDataclasses()
    t.test_dataclasses()

    t2 = TestTPESportParsers()
    t2.test_scoreview_to_standard_schema()

    t3 = TestTPESportHandlerOffline()
    t3.test_get_events()
    t3.test_get_results_offline()

    print("OK")
