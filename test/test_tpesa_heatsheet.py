import unittest
from pathlib import Path
from unittest.mock import patch

from octopus_cli.tool.pdf_converter import TpesaHeatsheetConverter


class TestTpesaHeatsheetParser(unittest.TestCase):
    """Heatsheet parsing is tested with synthetic table rows, not with a real PDF."""

    SYNTHETIC_ROWS = [
        ["第1項 7歲女子組 100公尺仰式 第1/1組"],
        ["檢錄", "水道", "姓名", "單位名稱", "報名成績", "比賽成績", "備註"],
        ["", "4", "王範例", "範例國小", "01:30.00", "", ""],
        ["", "5", "李範例", "範例186國小", "01:31.00", "", ""],
        ["第2項 低年級男子組 4*50公尺自由式接力 第1/1組"],
        ["", "3", "", "範例國小", "03:00.00", "", ""],
    ]

    def _extract(self):
        with patch.object(TpesaHeatsheetConverter, "_extract_raw_rows", return_value=self.SYNTHETIC_ROWS):
            return TpesaHeatsheetConverter(Path("synthetic.pdf")).extract()

    def test_columns(self):
        df = self._extract()
        self.assertEqual(list(df.columns), [
            "項次", "歲級", "項目", "組次", "組數", "水道", "姓名", "單位名稱", "報名成績", "比賽成績", "備註"
        ])

    def test_individual_event(self):
        df = self._extract()
        ev1 = df[df["項次"] == "1"]
        self.assertEqual(len(ev1), 2)
        self.assertEqual(ev1["歲級"].iloc[0], "7歲女子組")
        self.assertEqual(ev1["項目"].iloc[0], "100公尺仰式")

    def test_relay_team_kept_without_swimmer_name(self):
        df = self._extract()
        relays = df[df["項目"].str.contains("接力")]
        self.assertEqual(len(relays), 1)
        self.assertIn("範例國小", relays["單位名稱"].tolist())


if __name__ == "__main__":
    unittest.main()
