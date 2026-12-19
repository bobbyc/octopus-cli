#!/usr/bin/env python3
"""
Test script for TPSportReportSignPage parser

This script tests the TP Sport report score page parser against the sample HTML file.
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from octopus_cli.crawler.tp_sport_report_sign_page import TPSportReportSignPage


def test_parse_sample():
    """Test parsing the sample HTML file."""
    sample_file = Path(__file__).parent / 'samples' / 'tp-sport-report-sign-id-146.html'

    print(f"Testing TPSportReportSignPage parser")
    print(f"Sample file: {sample_file}")
    print("=" * 80)

    # Parse the file
    report = TPSportReportSignPage.from_file(str(sample_file))
    report.parse()

    # Display parser info
    print(f"\n{report}\n")

    # Display metadata
    print("Event Metadata:")
    print("-" * 80)
    for i, metadata in enumerate(report.get_metadata(), 1):
        print(f"\nGroup {i}:")
        print(f"  場次: {metadata.session}")
        print(f"  項目: {metadata.event_name}")
        print(f"  比賽時間: {metadata.competition_time}")
        print(f"  參賽人數: {metadata.participants_info}")
        print(f"  組別: {metadata.group_info}")
        print(f"  大會紀錄: {metadata.record_meet}")
        print(f"  全中運標準: {metadata.record_standard}")

    # Display results
    print("\n\nParsed Results:")
    print("-" * 80)
    df = report.get_dataframe()
    print(f"Total rows: {len(df)}")
    print(f"\nColumns: {list(df.columns)}")
    print(f"\nFirst few rows:")
    print(df.head(10).to_string())

    # Display summary statistics
    print("\n\nSummary Statistics:")
    print("-" * 80)
    print(f"Total swimmers: {len(df)}")
    print(f"Schools/teams: {df['單位名稱'].nunique()}")
    print(f"Groups: {df['組別'].nunique()}")

    # Display value counts
    print(f"\n\nSwimmers by school:")
    print(df['單位名稱'].value_counts().to_string())

    # Test CSV export
    output_file = Path(__file__).parent / 'output' / 'tp-sport-report-sign-id-146.csv'
    output_file.parent.mkdir(exist_ok=True)
    report.to_csv(str(output_file))
    print(f"\n\nCSV exported to: {output_file}")

    print("\n" + "=" * 80)
    print("Test completed successfully!")


if __name__ == "__main__":
    test_parse_sample()
