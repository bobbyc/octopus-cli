import pandas as pd
import re

from bs4 import BeautifulSoup
from io import StringIO

from .time import convert_time_format


def tpsport_parse_event_meta(content):

    # Parse the first table into a DataFrame
    t0 = pd.read_html(StringIO(str(content)), header=None)[0]

    re_match = r"場次：(\d+)"
    match = re.search(re_match, t0[0][0])
    if match:
        tag_idx = match.group(1)
    else:
        print(f"Regex failed to match: {t0[0][0]}")
        return None, None, None

    re_event = r"項目：([高|國|\d+].*[生組|合組])([x\d]+.*[式|接力])"
    match = re.search(re_event, t0[1][0])
    if match:
        tag_level, tag_event = match.groups()
    else:
        print(f"Regex failed to match: {t0[1][0]}")
        return None, None, None

    return tag_idx, tag_level, tag_event


def tpsport_parse_event_report(content):
    # Parse the second table into a DataFrame
    # columns=[ "單 位, "姓 名", "成 績", "名 次", "備 註"]
    t1 = pd.read_html(StringIO(str(content)), header=0)[0]
    t1 = t1.rename(
        columns={
            "單 位": "單位名稱",
            "姓 名": "姓名",
            "成 績": "比賽成績",
            "名 次": "名次",
            "備 註": "備註",
        }
    )

    # fill 0 to column "積分" if it is NaN
    t1["比賽成績"] = t1["比賽成績"].fillna("")
    t1["備註"] = t1["備註"].fillna("")
    return t1


def ctsa_parse_event_handbook(content):
    # Parse the second table into a DataFrame
    # columns=[ "序號", "賽程編號", "時間", "項目名稱", "賽別", "單位", "參賽者", "成績", "名次", "狀態", "組次", "水道", "備註"]
    t1 = pd.read_html(StringIO(str(content)), header=0)[0]

    # fill 0 to column "積分" if it is NaN
    t1["成績"] = t1["成績"].fillna("")
    t1["名次"] = t1["名次"].fillna(0)
    t1["備註"] = t1["備註"].fillna("")
    return t1


def tpsport_parse_html_report(html_content):
    # Parse the HTML content using BeautifulSoup
    soup = BeautifulSoup(html_content, "lxml")

    # Find all tables in the HTML
    tables = soup.find_all("table")

    if len(tables) < 2:
        print("Not enough tables found in the HTML content.")
        return None

    tag_idx, tag_level, tag_event = tpsport_parse_event_meta(tables[0])
    df_report = tpsport_parse_event_report(tables[1])
    df_report["項次"] = tag_idx
    df_report["歲級"] = tag_level
    df_report["項目"] = tag_event

    return df_report


def ctsa_parse_html_handbook(html_content):
    # Parse the HTML content using BeautifulSoup
    soup = BeautifulSoup(html_content, "lxml")

    # Find all tables in the HTML
    tables = soup.find_all("table")

    if len(tables) < 1:
        print("Not enough tables found in the HTML content.")
        return None

    # tag_idx, tag_level, tag_event = tpsport_parse_event_meta(tables[0])
    df_report = ctsa_parse_event_handbook(tables[0])
    # df_report["項次"] = tag_idx
    # df_report["歲級"] = tag_level
    # df_report["項目"] = tag_event

    return df_report
