"""Offline unit and CLI tests for TP DSport and ESport improvements."""

from pathlib import Path
from unittest.mock import patch
from typer.testing import CliRunner

from octopus_cli.cli.main import app
from octopus_cli.crawler.tp import (
    TPDSportAPIHander,
    tp_convert_json_to_dataframe,
    tp_convert_scoreview_to_dataframe,
)

DSPORT_FIXTURES = Path(__file__).parent / "fixtures" / "tp_dsport"
ESPORT_FIXTURES = Path(__file__).parent / "fixtures" / "tp_esport"


def test_scoreview_relay_names_keep_space_separator():
    raw = [
        {
            "Abbname": "範例國小",
            "Name": "王範例<br/>李範例<br />陳範例<br/>林範例",
            "Score": "2:10.00",
            "dRank": 1,
            "Rank": 1,
            "Remark": "",
        }
    ]
    df = tp_convert_scoreview_to_dataframe(raw)
    assert df.iloc[0]["姓名"] == "王範例 李範例 陳範例 林範例"


def test_history_json_handles_fewer_than_eight_ranks():
    raw = [
        {
            "Item": "4x50公尺男女混合接力",
            "lisRank": [
                "王範例<br/>李範例<br/>(範例國小)<br/>2:05.50",
                None,
                "",
            ],
        }
    ]
    df = tp_convert_json_to_dataframe(raw)
    assert len(df) == 1
    assert df.iloc[0]["名次"] == "1"
    assert df.iloc[0]["姓名"] == "王範例 李範例"
    assert df.iloc[0]["比賽成績"] == "00:02:05.50"


def test_get_events_caches_per_handler_and_guards_non_list():
    h = TPDSportAPIHander(114, "1", fixture_dir=str(DSPORT_FIXTURES))
    with patch.object(h, "api_event_list", wraps=h.api_event_list) as spy_ev:
        first = h.get_events()
        second = h.get_events()
        assert len(first) == len(second) > 0
        assert spy_ev.call_count == 1

    h_err = TPDSportAPIHander(114, "1")
    with patch.object(h_err, "api_event_list", return_value={"result": False}), patch.object(
        h_err, "api_item_list", return_value={"result": False}
    ):
        assert h_err.get_events() == []


def test_tpds_cli_ls_get_and_invalid_area_offline(tmp_path):
    runner = CliRunner()

    res_ls = runner.invoke(app, ["tpds", "ls", "--area", "1", "--year", "114", "--fixture-dir", str(DSPORT_FIXTURES)])
    assert res_ls.exit_code == 0, res_ls.output
    assert "200公尺自由式" in res_ls.output

    res_bad = runner.invoke(app, ["tpds", "get", "--area", "9"])
    assert res_bad.exit_code == 1
    assert "Invalid area" in res_bad.output

    res_hist = runner.invoke(
        app,
        [
            "tpds",
            "history",
            "--year",
            "114",
            "--area",
            "1",
            "--fixture-dir",
            str(DSPORT_FIXTURES),
            "--output-dir",
            str(tmp_path),
        ],
    )
    assert res_hist.exit_code == 0, res_hist.output
    assert (tmp_path / "114北市小東區_history.csv").exists()


def test_tpes_cli_ls_and_history_offline(tmp_path):
    runner = CliRunner()

    res_ls = runner.invoke(app, ["tpes", "ls", "--year", "113", "--fixture-dir", str(ESPORT_FIXTURES)])
    assert res_ls.exit_code == 0, res_ls.output
    assert "200公尺自由式" in res_ls.output

    res_hist = runner.invoke(
        app,
        [
            "tpes",
            "history",
            "--year",
            "113",
            "--fixture-dir",
            str(ESPORT_FIXTURES),
            "--output-dir",
            str(tmp_path),
        ],
    )
    assert res_hist.exit_code == 0, res_hist.output
    assert (tmp_path / "113北市小_history.csv").exists()
