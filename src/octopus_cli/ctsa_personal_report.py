"""
Personal Swimming Competition Report Generator

This script generates personalized PDF reports for swimmers by processing competition
data from multiple CTSA swimming meets. It creates a comprehensive performance
overview showing best times across different events and competitions.

Process Overview:
1. Load competition data from multiple CSV files (各項游泳比賽成績)
2. Filter records by swimmer name from a provided list
3. Create pivot table with events as rows and competitions as columns
4. Generate HTML report using template and convert to PDF

Data Schema:
Input CSV columns: 名次,歲級,項目,姓名,單位名稱,比賽成績,備註,水道,積分,賽事
Output focuses on: 項目,賽事,比賽成績 (event, meet, time)

"""

import argparse
import json
import os

import pandas as pd
import pdfkit
from bs4 import BeautifulSoup

from octopus_cli.crawler.time import convert_to_minutes_format
from octopus_cli.tool.dataframe import df_extract_unique_names
from octopus_cli.tool.path_safety import safe_output_path
from octopus_cli.tool.url_safety import validate_local_asset_path


def group_data_by_items_events(df, name, order_items, order_meet):
    """
    Create a pivot table showing swimmer's best times across events and competitions.

    Args:
        df (DataFrame): Competition data with swimmer records
        name (str): Swimmer name to filter records
        order_items (list): Ordered list of swimming events (項目)
        order_meet (list): Ordered list of meets (賽事)

    Returns:
        DataFrame: Pivot table with events as rows, meets as columns,
                  and best times as values. Missing values filled with '---'.

    Process:
        1. Filter records for specific swimmer by name
        2. Remove records without competition info (賽事)
        3. Apply categorical ordering for consistent display
        4. Create pivot table using 'max' to get best time per event/competition
        5. Fill missing values for cleaner presentation
    """
    filtered_df = df[df["姓名"].astype(str).str.contains(str(name), na=False, regex=False)].copy()
    filtered_df = filtered_df.dropna(subset=["賽事"])
    filtered_df["項目"] = pd.Categorical(filtered_df["項目"], categories=order_items, ordered=True)
    filtered_df["賽事"] = pd.Categorical(filtered_df["賽事"], categories=order_meet, ordered=True)
    filtered_df = filtered_df.sort_values(["項目", "賽事"])
    pivot_df = filtered_df.pivot_table(index="項目", columns="賽事", values="比賽成績", aggfunc="max", observed=False)
    pivot_df = pivot_df.fillna("---")

    # Convert all time values from "HH:MM:SS.ss" to "MM:SS.ss" format
    for col in pivot_df.columns:
        pivot_df[col] = pivot_df[col].apply(convert_to_minutes_format)

    return pivot_df


def build_pdf_options(*, report_css: str | None = None, report_banner: str | None = None) -> dict:
    """Return hardened wkhtmltopdf options for personal PDF report generation."""
    pdf_options: dict[str, object] = {
        "page-size": "A4",
        "margin-top": "8mm",
        "margin-right": "8mm",
        "margin-bottom": "8mm",
        "margin-left": "8mm",
        "disable-smart-shrinking": None,
        "disable-javascript": None,
        "disable-external-links": None,
        "load-error-handling": "abort",
        "load-media-error-handling": "abort",
        "encoding": "UTF-8",
        "no-outline": None,
    }
    if report_css or report_banner:
        pdf_options["enable-local-file-access"] = None
    return pdf_options


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate CTSA personal PDF reports from CSVs")
    parser.add_argument("--config", default="config.json", help="Path to config.json (default: ./config.json)")
    parser.add_argument(
        "--report-key",
        default=None,
        help="Only run a single report entry under config['report'] (default: run all enabled)",
    )
    args = parser.parse_args()

    # read "report" section from octopus_cli.config
    with open(args.config, "r", encoding="utf-8") as f:
        report_configs = json.load(f).get("report", None)
        if not report_configs:
            raise SystemExit("No 'report' section found in config.json")

    # Swimming events display order (項目) - organized by stroke type
    # Follows standard competition progression: Freestyle → Backstroke → Breaststroke → Butterfly → Individual Medley
    order_items = [
        # Freestyle events (自由式)
        "50公尺自由式", "100公尺自由式", "200公尺自由式", "400公尺自由式",
        # Backstroke events (仰式)
        "50公尺仰式", "100公尺仰式", "200公尺仰式",
        # Breaststroke events (蛙式)
        "50公尺蛙式", "100公尺蛙式", "200公尺蛙式",
        # Butterfly events (蝶式)
        "50公尺蝶式", "100公尺蝶式", "200公尺蝶式",
        # Individual Medley (混合式)
        "200公尺混合式",
        # Note: Relay events (接力) can be added if needed:
        # '4×50公尺混合式接力', '4×50公尺自由式接力', '4×100公尺混合式接力', '4×100公尺自由式接力'
    ]

    report_keys = [args.report_key] if args.report_key else list(report_configs.keys())
    for rg in report_keys:
        if rg not in report_configs:
            raise SystemExit(f"report key not found: {rg}")

        config = report_configs[rg]

        if config.get("generate_report", False) is False:
            print(f"Skipping report generation for {rg}.")
            continue

        csv_files = config["lookup_csv"] if config.get("lookup_csv", False) else None
        df_list = [pd.read_csv(f) for f in csv_files]
        df = pd.concat(df_list, ignore_index=True)

        report_dir = config.get("report_dir", None)
        report_meet = config.get("report_tour", "")
        report_team = config.get("report_team", [])

        meet_history = list(config.get("tour_history", []))
        meet_history.append(report_meet)

        swimmers = df_extract_unique_names(df, [report_meet], report_team)

        template_path = validate_local_asset_path(config.get("report_html"), field_name="report_html")
        with open(template_path, "r", encoding="utf-8") as f:
            html_template = f.read()

        soup = BeautifulSoup(html_template, "html.parser")

        report_css = config.get("report_css")
        link_tag = soup.find("link", id="stylesheet")
        if link_tag:
            if report_css:
                css_path = validate_local_asset_path(report_css, field_name="report_css")
                link_tag["href"] = str(css_path)
        else:
            print('Error: No link with id="stylesheet" found in template.')

        report_banner = config.get("report_banner")
        img_tag = soup.find("img", id="banner")
        if img_tag:
            if report_banner:
                banner_path = validate_local_asset_path(report_banner, field_name="report_banner")
                img_tag["src"] = str(banner_path)
        else:
            print('Error: No img with id="banner" found in template.')

        for name in swimmers:
            pivot_df = group_data_by_items_events(df, name, order_items, meet_history)
            html_table = pivot_df.reset_index().to_html(
                index=False, index_names=False, na_rep="", border=0, escape=True
            )

            table_soup = BeautifulSoup(html_table, "html.parser")
            report_table = soup.find("table", id="dataframe")
            if report_table:
                report_table.clear()
                for child in table_soup.find_all(["thead", "tbody"]):
                    report_table.append(child)
            else:
                print('Error: No table with id="dataframe" found in template.')

            report_title = soup.find("h1", id="report_title")
            if report_title:
                report_title.string = f"個人成績報告 - {name}"
            else:
                print('Error: No h1 with id="report_title" found in template.')

            html_output = str(soup)

            if report_dir:
                out_pdf = safe_output_path(report_dir, f"{name}.pdf", fallback="swimmer.pdf", strip_dirs=True)
                print(f"Generating personal report to {out_pdf}")
                os.makedirs(report_dir, exist_ok=True)
                pdf_options = build_pdf_options(report_css=report_css, report_banner=report_banner)
                pdfkit.from_string(
                    html_output,
                    str(out_pdf),
                    options=pdf_options,
                )


if __name__ == "__main__":
    main()
