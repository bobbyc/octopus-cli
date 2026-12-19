"""Offline tests for TP DSport teamview (dsport.tp.edu.tw) ScoreList parsing.

These tests use fixtures under test/fixtures/tp_dsport and do not require network.
"""

import json
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from octopus_cli.crawler.tp import TPDSportAPIHander, tp_convert_teamview_to_dataframe


FIXTURES_DIR = Path(__file__).parent / "fixtures" / "tp_dsport"


def load_json(filename: str):
    return json.loads((FIXTURES_DIR / filename).read_text(encoding="utf-8"))


class TestTPDSportTeamview:
    def test_convert_teamview_to_dataframe(self):
        raw = load_json("scorelist_area_1_tm_M_item_item9.json")
        df = tp_convert_teamview_to_dataframe(raw)

        assert not df.empty
        assert list(df.columns) == ["項次", "水道", "姓名", "單位名稱"]
        assert df.iloc[0]["姓名"]

    def test_handler_api_event_group_list_offline(self):
        h = TPDSportAPIHander(114, "1", fixture_dir=str(FIXTURES_DIR))
        raw = h.api_event_group_list("M", "item9")
        df = tp_convert_teamview_to_dataframe(raw)

        assert not df.empty
        assert list(df.columns) == ["項次", "水道", "姓名", "單位名稱"]


if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-q"]))


class TestTPDSportHeats:
    def _handler(self):
        return TPDSportAPIHander(year=115, area="1", fixture_dir=FIXTURES_DIR)

    def test_check_published(self):
        assert self._handler().api_check_heats_published() is True

    def test_school_heats(self):
        df = self._handler().get_heats(school="玉成")
        assert not df.empty
        assert set(df["單位名稱"]) == {"玉成"}
        assert list(df.columns)[:3] == ["日期", "開賽時間", "歲級"]
