import os
import sys
import re
import glob
import json
import pandas as pd

from octopus_cli.tool.dataframe import df_extract_unique_names, df_merge_from_csv

def main():

    # =============================================================================
    # DATA LOADING AND CONFIGURATION
    # =============================================================================

    # read "report" section from "config.json"
    with open('config.json', 'r', encoding='utf-8') as f:
        configs = json.load(f)

        record_configs = configs.get("records", None)
        if not record_configs:
            print("No 'report' section found in config.json, exiting.")
            exit(1)

        pb_configs = record_configs.get("pb", None)
        if not pb_configs:
            print("No 'pb' section found in config.json, exiting.")
            exit(1)

        # sort by date ascending, output as array
        tournament_configs = configs.get("tournaments", None)

    # Swimming events display order (項目) - organized by stroke type
    # Follows standard competition progression: Freestyle → Backstroke → Breaststroke → Butterfly → Individual Medley
    event_items = [
        # Freestyle events (自由式)
        '50公尺自由式', '100公尺自由式', '200公尺自由式', '400公尺自由式',
        # Backstroke events (仰式)
        '50公尺仰式', '100公尺仰式', '200公尺仰式',
        # Breaststroke events (蛙式)
        '50公尺蛙式', '100公尺蛙式', '200公尺蛙式',
        # Butterfly events (蝶式)
        '50公尺蝶式', '100公尺蝶式', '200公尺蝶式',
        # Individual Medley (混合式)
        '200公尺混合式'
    ]

    # Competition data sources - multiple tournament CSV files
    csv_files = pb_configs["lookup_csv"] if pb_configs.get("lookup_csv", False) else None

    # Combine all competition data into single DataFrame
    columns = ["姓名", "歲級", "項目", "單位名稱", "比賽成績", "賽事"]
    df = df_merge_from_csv(csv_files, columns=columns)

    # Load swimmer names for batch processing
    included_teams = pb_configs.get("included_teams", [])
    swimmers = df_extract_unique_names(df, [], included_teams)
    swimmers = ["範例選手"]

    for swimmer in swimmers:
        print(f"Loaded swimmer: {swimmer}")

        # find all best records where "姓名" = swimmers and "項目" == event items from df
        df_records = df[df["姓名"].isin(swimmers) & df["項目"].isin(event_items)]

        df_records["賽事日期"] = df_records["賽事"].map(lambda x: tournament_configs.get(x, {}).get("date", "2000-01-01"))
        df_records = df_records.sort_values(by=["姓名", "項目", "賽事日期"], ascending=[True, True, True])

        # df_records = df_records.drop_duplicates(subset=["姓名", "項目"], keep="first")
        df_records = df_records.reset_index(drop=True)
        df_records = df_records[["姓名", "歲級", "項目", "單位名稱", "比賽成績", "賽事"]]

        # sort "項目" by event_items order
        df_records["項目"] = pd.Categorical(df_records["項目"], categories=event_items, ordered=True)

        # Output the best records
        print(df_records)

if __name__ == "__main__":
    main()
