"""CTSA team report crawler (fixture-first).

Fetches the CTSA "team view" report table for a specific meet + team + date.

This script is intentionally non-interactive. Provide IDs explicitly.

Output:
- `<name>.team.csv` (raw/source table as rendered by CTSA)
"""

import argparse
import re
from io import StringIO
from pathlib import Path
from typing import Dict, Optional

import pandas as pd
from bs4 import BeautifulSoup

from octopus_cli.crawler.ctsa_team_api import (
    CTSATeamReportAPIHandler,
    FetchSpec,
    build_url_with_params,
    team_report_fixture_name,
)
from octopus_cli.tool.path_safety import safe_output_path
from octopus_cli.tool.schema import safe_to_csv


def _extract_form_data(soup: BeautifulSoup, *, team_id: str) -> Dict[str, str]:
    form = soup.find("form", {"name": "aspnetForm"})
    if not form:
        return {}

    inputs = form.find_all("input")
    data: Dict[str, str] = {inp.get("name"): (inp.get("value") or "") for inp in inputs if inp.get("name")}

    if "ctl00$ContentPlaceHolder1$Btn_Search" in data:
        del data["ctl00$ContentPlaceHolder1$Btn_Search"]
    if "ctl00$ContentPlaceHolder1$Btn_Clear" in data:
        del data["ctl00$ContentPlaceHolder1$Btn_Clear"]

    # Preserve dropdown selections when possible.
    if "ctl00$ContentPlaceHolder1$DD_Parent_Unit_Name" in data:
        data["ctl00$ContentPlaceHolder1$DD_Parent_Unit_Name"] = str(team_id)

    return data


def _extract_max_page(soup: BeautifulSoup) -> int:
    # Pager links typically look like:
    # javascript:__doPostBack('...GridView1','Page$2')
    max_page = 1
    for a in soup.find_all("a"):
        href = a.get("href") or ""
        m = re.search(r"Page\$(\d+)", href)
        if m:
            max_page = max(max_page, int(m.group(1)))
    return max_page


def main() -> None:
    parser = argparse.ArgumentParser(description="CTSA team report crawler (meet/team/date → CSV)")
    parser.add_argument("--meet-id", required=True, help="CTSA Activity_ID")
    parser.add_argument("--team-id", required=True, help="CTSA parent unit id (puid)")
    parser.add_argument("--report-date", required=True, help="Date filter (e.g. 2025/09/28)")
    parser.add_argument("--cache-dir", default=None, help="Cache directory for fetched HTML (optional)")
    parser.add_argument("--fixture-dir", default=None, help="Fixture directory for offline runs (optional)")
    parser.add_argument("--output-dir", default=".", help="Where to write outputs (default: current dir)")
    parser.add_argument("--name", default=None, help="Override output basename")
    parser.add_argument("--max-pages", type=int, default=999, help="Safety cap for pagination")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    out_name = args.name or f"ctsa_team_activity_{args.meet_id}_team_{args.team_id}"

    params: Dict[str, str] = {
        "r7": "0B",
        "r9": "",
        "r23": "",
        "puid": str(args.team_id),
        "uid": "",
        "str": "",
        "glid": "",
        "gd": str(args.report_date),
        "Activity_ID": str(args.meet_id),
    }

    handler = CTSATeamReportAPIHandler(cache_dir=args.cache_dir, fixture_dir=args.fixture_dir)

    page = 1
    max_page_seen: Optional[int] = None
    form_data: Optional[Dict[str, str]] = None
    tables: list[pd.DataFrame] = []

    while True:
        url = build_url_with_params("https://ctsa.utk.com.tw/CTSA/public/race/default.aspx", params)
        fixture_name = team_report_fixture_name(
            activity_id=str(args.meet_id),
            team_id=str(args.team_id),
            report_date=str(args.report_date),
            page=page,
        )
        method = "POST" if form_data else "GET"
        spec = FetchSpec(url=url, fixture_name=fixture_name, method=method, form_data=form_data)
        html = handler.fetch_html_fixture_or_network(spec)

        soup = BeautifulSoup(html, "lxml")

        if max_page_seen is None:
            max_page_seen = _extract_max_page(soup)

        html_tables = soup.find_all("table")
        if not html_tables:
            break

        try:
            df_report = pd.read_html(StringIO(str(html_tables[0])), header=0)[0]
        except ValueError:
            break

        if df_report.empty:
            break

        tables.append(df_report)

        if page >= max_page_seen:
            break
        if page >= args.max_pages:
            break

        form_data = _extract_form_data(soup, team_id=str(args.team_id))
        if not form_data:
            break

        page += 1
        form_data["__EVENTTARGET"] = "ctl00$ContentPlaceHolder1$GridView1"
        form_data["__EVENTARGUMENT"] = f"Page${page}"

    if not tables:
        raise SystemExit("No report tables parsed; check IDs/date or fixtures.")

    out_df = pd.concat(tables, ignore_index=True)
    out_path = safe_output_path(output_dir, f"{out_name}.team.csv", fallback="ctsa_team.team.csv", strip_dirs=True)
    safe_to_csv(out_df, out_path, index=False, encoding="utf-8")
    print(f"Wrote team report CSV: {out_path} ({len(out_df)} rows)")


if __name__ == "__main__":
    main()
