import unittest
from pathlib import Path
from unittest.mock import patch
import pandas as pd
from octopus_cli.tool.pdf_converter import LionHeatsheetConverter
from octopus_cli.crawler.lion import lion_parse_event_title


class TestLionParser(unittest.TestCase):
    def setUp(self):
        self.pdf_path = Path("synthetic-lion-heatsheet.pdf")  # never opened; rows are mocked

    def test_lion_parse_event_title(self):
        item, age, event = lion_parse_event_title("第1項 7-8歲 女子組 50公尺 蝶式 第1/1組")
        self.assertEqual(item, "1")
        self.assertEqual(age, "7-8歲女子組")
        self.assertEqual(event, "50公尺蝶式")

        item, age, event = lion_parse_event_title("第8項 8歲 女子組 100公尺 仰式 第1/1組")
        self.assertEqual(item, "8")
        self.assertEqual(age, "8歲女子組")
        self.assertEqual(event, "100公尺仰式")

        item, age, event = lion_parse_event_title("第11項(第12項合併組) 17歲以上 女、男子組 100公尺 蝶式 第1/1組")
        self.assertEqual(item, "11")
        self.assertEqual(age, "17歲以上女、男子組")
        self.assertEqual(event, "100公尺蝶式")

        item, age, event = lion_parse_event_title("第47項 17歲以上 女子組 100公尺 第1/1組")
        self.assertEqual(item, "47")
        self.assertEqual(age, "17歲以上女子組")
        self.assertEqual(event, "100公尺捷式")



    SYNTHETIC_ROWS = [
        ["第1項 7-8歲 女子組 50公尺 蝶式 第1/1組"],
        ["檢錄", "水道", "姓名", "單位名稱", "報名成績", "比賽成績", "備註"],
        ["", "3", "王範例", "範例國小", "00:40.00", "", ""],
        ["", "4", "李範例", "範例186國小", "00:41.00", "", ""],
        ["", "5", "", "", "", "", ""],
        ["第11項(第12項合併組) 17歲以上 女、男子組 100公尺 蝶式 第1/2組"],
        ["", "7", "陳範例", "範例游泳隊", "01:10.00", "", "(第2項)"],
    ]

    def _extract(self):
        with patch.object(LionHeatsheetConverter, "_extract_raw_rows", return_value=self.SYNTHETIC_ROWS):
            return LionHeatsheetConverter(self.pdf_path).extract()

    def test_extract_synthetic_rows(self):
        df = self._extract()
        # The empty lane is skipped
        self.assertEqual(len(df), 3)
        self.assertEqual(list(df["項次"].unique()), ["1", "11"])

        ev1 = df[df["項次"] == "1"]
        self.assertEqual(len(ev1), 2)
        self.assertEqual(ev1["歲級"].iloc[0], "7-8歲女子組")
        self.assertEqual(ev1["項目"].iloc[0], "50公尺蝶式")
        self.assertEqual(ev1["水道"].tolist(), ["3", "4"])

        ev11 = df[df["項次"] == "11"].iloc[0]
        self.assertEqual(ev11["歲級"], "17歲以上女、男子組")
        self.assertEqual(ev11["項目"], "100公尺蝶式")
        self.assertEqual(ev11["組次"], "1")
        self.assertEqual(ev11["組數"], "2")
        self.assertEqual(ev11["備註"], "(第2項)")

    def test_columns(self):
        df = self._extract()
        self.assertEqual(list(df.columns), [
            "項次", "歲級", "項目", "組次", "組數", "水道", "姓名", "單位名稱", "報名成績", "比賽成績", "備註"
        ])


if __name__ == "__main__":
    unittest.main()
