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
    filtered_df = df[df["姓名"].str.contains(name, na=False)]
    filtered_df = filtered_df.dropna(subset=["賽事"])
    filtered_df["項目"] = pd.Categorical(filtered_df["項目"], categories=order_items, ordered=True)
    filtered_df["賽事"] = pd.Categorical(filtered_df["賽事"], categories=order_meet, ordered=True)
    filtered_df = filtered_df.sort_values(["項目", "賽事"])
    pivot_df = filtered_df.pivot_table(index="項目", columns="賽事", values="比賽成績", aggfunc="max", observed=False)
    pivot_df = pivot_df.fillna("---")
    # print( pivot_df.columns)

    # Convert all time values from "HH:MM:SS.ss" to "MM:SS.ss" format
    for col in pivot_df.columns:
        pivot_df[col] = pivot_df[col].apply(convert_to_minutes_format)

    return pivot_df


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

# =============================================================================
# REPORT GENERATION LOOP
# =============================================================================

    report_keys = [args.report_key] if args.report_key else list(report_configs.keys())
    for rg in report_keys:
        if rg not in report_configs:
            raise SystemExit(f"report key not found: {rg}")

        config = report_configs[rg]

        if config.get("generate_report", False) is False:
            print(f"Skipping report generation for {rg}.")
            continue

    # Meet data sources - multiple meet CSV files
        csv_files = config["lookup_csv"] if config.get("lookup_csv", False) else None

    # Combine all competition data into single DataFrame
        df_list = [pd.read_csv(f) for f in csv_files]
        df = pd.concat(df_list, ignore_index=True)

    # =============================================================================
    # DISPLAY ORDER CONFIGURATION
    # =============================================================================

    # Report directory for saving generated reports
        report_dir = config.get("report_dir", None)

    # Team name for filtering (單位名稱)
        report_meet = config.get("report_tour", "")
        report_team = config.get("report_team", [])

    # Meet chronological order (賽事)
        meet_history = config.get("tour_history", [])
        meet_history.append(report_meet)

    # Load swimmer names for batch processing
        swimmers = df_extract_unique_names(df, [report_meet], report_team)
    # swimmers = ["範例選手"]

    # =============================================================================
    # Prepare report template
    # =============================================================================

        template_path = config.get("report_html")
        with open(template_path, "r", encoding="utf-8") as f:
            html_template = f.read()

    # Parse template and inject swimmer's performance data
        soup = BeautifulSoup(html_template, "html.parser")

    # Replace css path for id='stylesheet'
        link_tag = soup.find("link", id="stylesheet")
        if link_tag:
            link_tag["href"] = config.get("report_css")
        else:
            print('Error: No link with id="stylesheet" found in template.')

    # Replace banner image path for id='banner'
        img_tag = soup.find("img", id="banner")
        if img_tag:
            img_tag["src"] = config.get("report_banner")
        else:
            print('Error: No img with id="banner" found in template.')

    # Generate individual reports for each swimmer
        for name in swimmers:

        # Create performance data table for current swimmer
            pivot_df = group_data_by_items_events(df, name, order_items, meet_history)

        # Convert DataFrame to HTML table for embedding
            html_table = pivot_df.reset_index().to_html(index=False, index_names=False, na_rep="", border=0)

        # Replace placeholder table with swimmer's actual data
            table_soup = BeautifulSoup(html_table, "html.parser")
            report_table = soup.find("table", id="dataframe")
            if report_table:
                report_table.clear()
                for child in table_soup.find_all(["thead", "tbody"]):
                    report_table.append(child)
            else:
                print('Error: No table with id="dataframe" found in template.')

        # Replace title image path for id='title'
            report_title = soup.find("h1", id="report_title")
            if report_title:
                report_title.string = f"個人成績報告 - {name}"
            else:
                print('Error: No h1 with id="report_title" found in template.')

        # Generate final HTML output
            html_output = str(soup)

            if report_dir:
                out_pdf = safe_output_path(report_dir, f"{name}.pdf", fallback="swimmer.pdf", strip_dirs=True)
                print(f"Generating personal report to {out_pdf}")
                os.makedirs(report_dir, exist_ok=True)
                pdf_options = {
                    "page-size": "A4",
                    "margin-top": "8mm",
                    "margin-right": "8mm",
                    "margin-bottom": "8mm",
                    "margin-left": "8mm",
                    "disable-smart-shrinking": None,
                    "encoding": "UTF-8",
                    "no-outline": None,
                }
                if config.get("report_css") or config.get("report_banner"):
                    pdf_options["enable-local-file-access"] = None
                pdfkit.from_string(
                    html_output,
                    str(out_pdf),
                    options=pdf_options,
                )


if __name__ == "__main__":
    main()
