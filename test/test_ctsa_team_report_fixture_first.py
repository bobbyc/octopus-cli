from __future__ import annotations

from pathlib import Path

import pandas as pd


def test_ctsa_team_report_fixture_first_writes_csv(tmp_path: Path, monkeypatch) -> None:
    # Run the CLI in fixture-only mode (no network).
    from octopus_cli import ctsa_team_report

    fixture_dir = Path(__file__).parent / "fixtures" / "ctsa_team"

    out_dir = tmp_path / "out"
    out_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(
        "sys.argv",
        [
            "ctsa_team_report.py",
            "--meet-id",
            "108",
            "--team-id",
            "1234",
            "--report-date",
            "2025/09/28",
            "--fixture-dir",
            str(fixture_dir),
            "--output-dir",
            str(out_dir),
            "--name",
            "ctsa_team_test",
        ],
    )

    ctsa_team_report.main()

    out_path = out_dir / "ctsa_team_test.team.csv"
    assert out_path.exists()

    df = pd.read_csv(out_path)
    assert list(df.columns) == ["姓名", "項目", "比賽成績"]
    assert len(df) == 2
    assert df.iloc[0]["姓名"] == "張三"
    assert df.iloc[1]["姓名"] == "李四"
