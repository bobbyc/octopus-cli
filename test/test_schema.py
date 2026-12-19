"""Contract tests verifying the unified 9-column CSV schema across sources."""

import pandas as pd

from octopus_cli.crawler.ctsa_api import ctsa_results_to_standard_schema
from octopus_cli.crawler.kcsat import kcsat_convert_to_standard_schema
from octopus_cli.crawler.kmaf import kmaf_convert_to_standard_schema
from octopus_cli.crawler.ntcs import NTCSEvent, ntcs_convert_to_standard_schema
from octopus_cli.crawler.tp import tp_convert_to_standard_schema
from octopus_cli.crawler.tp_sport_api import tpsport_results_to_standard_schema
from octopus_cli.crawler.tsa import Competition, Event, TSAAPIHandler
from octopus_cli.crawler.tycs import TycsEvent, TycsGroup, tycs_convert_to_standard_schema
from octopus_cli.tool.schema import STANDARD_RESULT_COLUMNS, standardize_result_df


def test_standardize_result_df_aliases_and_time():
    raw = pd.DataFrame(
        {
            "名次": ["1"],
            "組別": ["10歲級男子組"],
            "競賽項目": ["50公尺自由式"],
            "選手": ["王　範例"],
            "單位": ["範例國小"],
            "成績": ["32.15"],
            "賽別": ["決賽"],
            "註記": ["破大會"],
        }
    )
    out = standardize_result_df(raw, meet_name="範例賽")
    assert list(out.columns) == STANDARD_RESULT_COLUMNS
    row = out.iloc[0].to_dict()
    assert row["姓名"] == "王 範例"
    assert row["單位名稱"] == "範例國小"
    assert row["比賽成績"] == "00:00:32.15"
    assert row["賽事"] == "範例賽"
    assert row["賽制"] == "決賽"
    assert row["備註"] == "破大會"


def test_all_source_converters_match_standard_columns_and_time():
    ctsa_df = ctsa_results_to_standard_schema(
        pd.DataFrame(
            {
                "名次": ["1"],
                "歲級": ["11歲組"],
                "項目": ["100公尺自由式"],
                "姓名": ["王範例"],
                "單位名稱": ["範例國小"],
                "比賽成績": ["1:05.20"],
                "備註": [""],
                "賽制": ["預賽"],
            }
        ),
        meet_name="CTSA",
    )
    assert list(ctsa_df.columns) == STANDARD_RESULT_COLUMNS
    assert ctsa_df.iloc[0]["比賽成績"] == "00:01:05.20"

    tps_df = tpsport_results_to_standard_schema(
        pd.DataFrame(
            {
                "名次": ["1"],
                "歲級": ["國小男"],
                "項目": ["50公尺自由式"],
                "姓名": ["1001　王範例"],
                "單位名稱": ["範例國小"],
                "比賽成績": ["31.50"],
                "備註": [""],
                "賽制": ["決賽"],
            }
        ),
        tournament_name="TPS",
    )
    assert list(tps_df.columns) == STANDARD_RESULT_COLUMNS
    assert tps_df.iloc[0]["比賽成績"] == "00:00:31.50"
    assert tps_df.iloc[0]["賽制"] == "決賽"

    tp_df = tp_convert_to_standard_schema(
        pd.DataFrame({"名次": ["1"], "姓名": ["王範例"], "單位名稱": ["範例國小"], "比賽成績": ["30.00"]}),
        level_name="男子組",
        event_name="50公尺自由式",
        competition_name="TP",
    )
    assert list(tp_df.columns) == STANDARD_RESULT_COLUMNS
    assert tp_df.iloc[0]["賽制"] == "決賽"

    kcsat_df = kcsat_convert_to_standard_schema(
        pd.DataFrame({"名次": ["1"], "運動員": ["王範例"], "泳隊名稱": ["範例國小"], "比賽成績": ["30.00"], "備註": [""]}),
        level_name="國小組",
        event_name="50公尺自由式-計時決賽",
        meet_name="KCSAT",
    )
    assert list(kcsat_df.columns) == STANDARD_RESULT_COLUMNS
    assert kcsat_df.iloc[0]["賽制"] == "計時決賽"

    kmaf_df = kmaf_convert_to_standard_schema(
        pd.DataFrame({"名次": ["1"], "選手": ["王範例"], "單位": ["範例國小"], "比賽成績": ["30.00"], "備註": [""]}),
        level_name="國小組",
        event_name="50公尺自由式",
        competition_name="KMAF",
    )
    assert list(kmaf_df.columns) == STANDARD_RESULT_COLUMNS
    assert kmaf_df.iloc[0]["賽制"] == "決賽"

    tsa_df = TSAAPIHandler()._standardize_results(
        pd.DataFrame({"名次": ["1"], "姓名": ["王範例"], "單位": ["範例國小"], "比賽成績": ["30.00"], "備註": [""]}),
        Competition(id="1", name="TSA"),
        Event(id="1", name="50公尺自由式", level_name="國小組", order_id=1),
    )
    assert list(tsa_df.columns) == STANDARD_RESULT_COLUMNS

    ntcs_df = ntcs_convert_to_standard_schema(
        pd.DataFrame({"名次": ["1"], "姓名": ["王範例"], "單位": ["範例國小"], "決賽成績": ["30.00"], "備註": [""]}),
        NTCSEvent(name="男生組游泳50公尺自由式決賽", mitem="1", group="男生組", date="", time=""),
        "NTCS",
    )
    assert list(ntcs_df.columns) == STANDARD_RESULT_COLUMNS
    assert ntcs_df.iloc[0]["項目"] == "50公尺自由式"
    assert ntcs_df.iloc[0]["賽制"] == "決賽"

    tycs_df = tycs_convert_to_standard_schema(
        pd.DataFrame({"名次": ["1"], "姓名": ["王範例"], "單位": ["範例國小"], "成績": ["30.00"], "賽別": ["預賽"], "註記": [""]}),
        TycsEvent(id="1", name="50公尺自由式", report_id="1"),
        TycsGroup(name="男甲組", report_id="1"),
        "TYCS",
    )
    assert list(tycs_df.columns) == STANDARD_RESULT_COLUMNS
    assert tycs_df.iloc[0]["賽制"] == "預賽"
