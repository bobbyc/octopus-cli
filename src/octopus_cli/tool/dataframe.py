import os
import re
import pandas as pd

from octopus_cli.crawler.time import df_standardize_time_record
from octopus_cli.tool.schema import (
    STANDARD_HEATSHEET_COLUMNS,
    STANDARD_RESULT_COLUMNS,
    standardize_result_df,
)

def df_merge_from_csv(tour_csv_list, columns, tour_name_pattern=None):
    """
    Consolidates multiple swimming competition CSV files into a single standardized DataFrame.

    Args:
        tour_csv_list (list): List of tournament csv file paths, each named {tournament}.csv
        columns (list): List specifying desired column order in output DataFrame
        tour_name_pattern (str, optional): Regex pattern to extract tournament name from filename

    Returns:
        pandas.DataFrame: Merged and standardized DataFrame with consistent time formatting

    Processing steps:
        1. Loads CSV files using {tournament}.csv naming pattern
        2. Adds '賽事' column to identify source tournament
        3. Concatenates all tournament data
        4. Reorders/filters columns according to columns parameter
        5. Standardizes swimming times in '比賽成績' column
    """
    merged_dfs = []
    for csv_path in tour_csv_list:
        # extract turnament name from filename (remove .csv extension)
        dfs = pd.read_csv(csv_path, encoding='utf-8-sig')
        if tour_name_pattern:
            tour_name = re.sub(tour_name_pattern, '', os.path.basename(csv_path))
            dfs["賽事"] = tour_name
        merged_dfs.append(dfs)
    merged_df = pd.concat(merged_dfs, ignore_index=True)
    merged_df = merged_df[columns]
    merged_df = df_standardize_time_record(merged_df, "比賽成績")
    return merged_df

def df_extract_unique_names(df, filter_tours, filter_teams):
    """
    Extracts unique swimmer names from a DataFrame based on specified event and team(s).

    Args:
        df (pandas.DataFrame): The DataFrame containing swimmer data.
        filter_tour (str): The event name to filter by (column '賽事').
        filter_team (list): The team names to filter by (column '單位名稱').

    Returns:
        list: A list of unique swimmer names (column '姓名') matching the given event and teams.
    """

    if filter_tours == None or filter_tours == "":
        names = df[(df['單位名稱'].isin(filter_teams))]['姓名'].dropna().unique().tolist()
    else:
        names = df[(df['賽事'].isin(filter_tours)) & (df['單位名稱'].isin(filter_teams))]['姓名'].dropna().unique().tolist()
    return names
