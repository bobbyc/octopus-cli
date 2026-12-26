import os
import sys
import re
import glob
import json

from octopus_cli.tool.dataframe import df_merge_from_csv
from octopus_cli.tool.path_safety import safe_output_path
from octopus_cli.tool.schema import safe_to_csv


def main():

    # read "merge" section form "config.json"
    with open("config.json", "r", encoding="utf-8") as f:
        config = json.load(f).get("merge", None)

    csv_files = []
    if config.get("glob_csv", False):
        # Find all CSV files matching the pattern 'glob_csv' in config.json
        print(f"Using glob pattern: {config['glob_csv']}")
        csv_files = glob.glob(config["glob_csv"])
        csv_files.sort()
        print(f"Found {len(csv_files)} files: {csv_files}")
    else:
        print("No glob pattern found in config.json, exiting.")
        sys.exit(1)

    # usage
    columns = config["columns"] if config.get("columns", False) else []
    tour_name_pattern = config.get("tour_name_pattern", None)
    merged_df = df_merge_from_csv(csv_files, columns=columns, tour_name_pattern=tour_name_pattern)

    # save to csv
    output_path = config.get("output_dir", ".")
    output_prefix = config.get("name", None)
    if output_prefix:
        os.makedirs(output_path, exist_ok=True)
        output_file = safe_output_path(output_path, f"{output_prefix}.csv", fallback="merged.csv", strip_dirs=True)
        safe_to_csv(merged_df, output_file, index=False)
    else:
        print("No 'output_prefix' path found in config.json, skipping save.")

    # filter "單位名稱" if "team_filter" is specified in config.json
    team_filter = config.get("team_filter", False)
    if team_filter and output_prefix:
        os.makedirs(output_path, exist_ok=True)
        for key, filter in team_filter.items():
            filtered_df = merged_df[merged_df["單位名稱"].isin(filter)]
            output_file = safe_output_path(
                output_path,
                f"{output_prefix}-{key}.csv",
                fallback="merged-filtered.csv",
                strip_dirs=True,
            )
            safe_to_csv(filtered_df, output_file, index=False)


if __name__ == "__main__":
    main()
