import os
import sys
import re
import pandas as pd

from datetime import datetime
from io import StringIO

# Determine the directory of the current script
current_dir = os.path.dirname(os.path.abspath(__file__))

# Add the parent directory to the sys.path
parent_dir = os.path.abspath(os.path.join(current_dir, os.pardir))
sys.path.insert(0, parent_dir)

from octopus_cli.crawler.time import df_standardize_time_record
from octopus_cli.crawler.tp import tp_handbook_parse_event_title
from octopus_cli.tool.schema import safe_to_csv


def str_time_round_down_with_offset(time_str, offset=0, round_down=0):
    """
    Converts a time string to a datetime object, rounding down the time to the nearest minute and applying an optional offset to the minutes.

    Args:
        time_str (str): The time string in the format "HH:MM:SS".
        offset (int, optional): The number of minutes to add to the time. Defaults to 0.

    Returns:
        datetime: A datetime object representing the rounded down time with the applied offset.
    """

    time_str = time_str.strip()
    if not time_str:
        return datetime.strptime("00:00:00", "%H:%M:%S")

    # split the time string by ":"
    hour, minute, second = time_str.split(":")
    hour = int(hour)
    minute = int(minute) + offset

    # round down the minute to the nearest round_down
    if round_down > 0:
        minute = minute - (minute % round_down)

    # print(f"{time_str}  hour: {hour}, minute: {minute}")
    return datetime.strptime(f"{hour:02d}:{minute:02d}:00", "%H:%M:%S")


def tp_handbook_merge_events(csv_handbook, csv_events, calibration={}):

    # Read the CSV file into a list of DataFrames
    with open(csv_handbook, "r", encoding="utf-8") as f_handbook:
        content_handbook = f_handbook.read()

    df_event_name = pd.read_csv(csv_events, encoding="utf-8", header=None).fillna("")

    # Split the content by the delimiter
    columns = ["水道", "單位名稱", "姓名", "報名成績", "比賽成績", "備註"]
    spliter = r"" + ",".join(columns) + r",\n"
    tables = re.split(spliter, content_handbook)

    # Read each table into a DataFrame and store in a list
    df_events = [pd.read_csv(StringIO(table), header=None, engine="python") for table in tables if table]

    # initialize the time_event
    time_event = calibration["0"]

    for idx, row in df_event_name.iterrows():
        e_title = row[0]
        e_idx, e_gender, e_event, e_group, e_groups = tp_handbook_parse_event_title(e_title)
        # print(f"event_name: {e_title}, event_idx: {e_idx}, gender: {e_gender} event: {e_event}, event_group: {e_group}")

        if e_idx in calibration:
            time_event = calibration[e_idx]
            calibration.pop(e_idx)

        # add event information to the table
        event = df_events[idx]
        event.columns = columns
        event["項次"] = int(e_idx)
        event["歲級"] = e_gender
        event["項目"] = e_event
        event["分組"] = f"{e_group}/{e_groups}"
        event["比賽時間"] = time_event.strftime("%H:%M:%S")

        # convert time string to "HH:MM:SS.ss" format
        event = df_standardize_time_record(event, "報名成績")

        # add time lapse for next start time
        max_time = max([str_time_round_down_with_offset(str_time, 2) for str_time in event["報名成績"]])
        time_diff = max_time - datetime.strptime("00:00:00", "%H:%M:%S")
        time_event = time_event + time_diff

    # Concatenate the list of DataFrames into a single DataFrame
    df_merge = pd.concat(df_events, ignore_index=True)

    # reorder columns
    df_merge = df_merge[
        ["項次", "歲級", "項目", "分組", "水道", "姓名", "單位名稱", "報名成績", "比賽成績", "比賽時間", "備註"]
    ]
    return df_merge


def tp_handbook_team(df_merge, team_name, output_csv_path):
    """
    Write the rows of one team (column '單位名稱' equals team_name) to a CSV file.
    """
    df_team = df_merge[df_merge["單位名稱"] == team_name]
    df_team = df_team[["項次", "歲級", "項目", "分組", "水道", "姓名", "比賽時間"]]

    safe_to_csv(df_team, output_csv_path, index=False)


# add main function
if __name__ == "__main__":

    if len(sys.argv) < 2:
        print("Usage: python -m octopus_cli.tp_handbook <handbook.csv> [team_name]")
        sys.exit(1)

    csv_handbook = sys.argv[1]
    # remove .csv and add events.csv at the end of csv_handbook
    csv_name = f"{csv_handbook[:-4]}"
    csv_events = f"{csv_name}.events.csv"
    csv_merged = f"{csv_name}.merged.csv"

    calibration = {
        "0": "08:15:00.00",
        "1": "08:15:00.00",
        "14": "11:00:00.00",
        "16": "13:15:00.00",
    }

    # convert calibrations to datetime object
    calibration = {key: datetime.strptime(value, "%H:%M:%S.%f") for key, value in calibration.items()}

    # divide the table into multiple tables
    df_merge = tp_handbook_merge_events(csv_handbook, csv_events, calibration=calibration)

    if len(sys.argv) >= 3:
        tp_handbook_team(df_merge, sys.argv[2], f"{csv_name}.team.csv")

    # output to csv
    safe_to_csv(df_merge, csv_merged, index=False)
