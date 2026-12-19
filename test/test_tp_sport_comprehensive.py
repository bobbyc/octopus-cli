#!/usr/bin/env python3
"""
Comprehensive test suite for TPSportReportSignPage parser

This test suite covers:
1. Basic parsing functionality
2. Edge cases (empty rows, missing data, special characters)
3. Multiple groups handling
4. Time format variations
5. Error handling
"""

import sys
from pathlib import Path
import pandas as pd

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from octopus_cli.crawler.tp_sport_report_sign_page import TPSportReportSignPage


class TestTPSportReportSignPage:
    """Comprehensive test cases for TP Sport report page parser"""

    def test_basic_parsing(self):
        """Test 1: Basic parsing functionality"""
        print("\n" + "=" * 80)
        print("TEST 1: Basic Parsing")
        print("=" * 80)

        sample_file = Path(__file__).parent / "samples" / "tp-sport-report-sign-id-146.html"

        report = TPSportReportSignPage.from_file(str(sample_file))
        report.parse()

        # Verify metadata
        metadata_list = report.get_metadata()
        assert len(metadata_list) > 0, "Should have at least one metadata entry"
        assert metadata_list[0].session, "Session should not be empty"
        assert metadata_list[0].event_name, "Event name should not be empty"

        # Verify results
        df = report.get_dataframe()
        assert len(df) > 0, "Should have parsed results"
        assert "參賽成績" in df.columns, "Should have '參賽成績' column"
        assert "比賽成績" in df.columns, "Should have '比賽成績' column"
        assert "水道" in df.columns, "Should have '水道' column"

        print(f"✓ Parsed {len(df)} swimmers from {len(metadata_list)} groups")
        print(f"✓ Event: {metadata_list[0].event_name}")
        print(f"✓ Columns: {list(df.columns)}")

    def test_empty_rows_handling(self):
        """Test 2: Handling of empty rows"""
        print("\n" + "=" * 80)
        print("TEST 2: Empty Rows Handling")
        print("=" * 80)

        sample_file = Path(__file__).parent / "samples" / "tp-sport-report-sign-id-146.html"

        report = TPSportReportSignPage.from_file(str(sample_file))
        report.parse()
        df = report.get_dataframe()

        # Check that empty rows are filtered out
        empty_swimmers = df[(df["單位名稱"].str.strip() == "") & (df["姓名"].str.strip() == "")]
        assert len(empty_swimmers) == 0, "Empty rows should be filtered out"

        print("✓ Empty rows correctly filtered (found 0 empty rows)")
        print(f"✓ Total valid swimmers: {len(df)}")

    def test_time_field_fallback(self):
        """Test 3: Time field fallback logic (比賽成績 -> 參賽成績)"""
        print("\n" + "=" * 80)
        print("TEST 3: Time Field Fallback")
        print("=" * 80)

        sample_file = Path(__file__).parent / "samples" / "tp-sport-report-sign-id-146.html"

        report = TPSportReportSignPage.from_file(str(sample_file))
        report.parse()
        df = report.get_dataframe()

        # Check that times are populated
        non_empty_times = df[df["參賽成績"].str.strip() != ""]
        assert len(non_empty_times) > 0, "Should have non-empty times"

        # Verify time format
        sample_times = df["參賽成績"].dropna().head(5)
        for time in sample_times:
            if time and str(time).strip():
                # Time should contain colons or be in proper format
                assert ":" in str(time) or "." in str(time), f"Invalid time format: {time}"

        print(f"✓ Found {len(non_empty_times)} entries with times")
        print(f"✓ Sample times: {list(sample_times)}")

    def test_multiple_groups(self):
        """Test 4: Multiple groups/heats handling"""
        print("\n" + "=" * 80)
        print("TEST 4: Multiple Groups Handling")
        print("=" * 80)

        sample_file = Path(__file__).parent / "samples" / "tp-sport-report-sign-id-146.html"

        report = TPSportReportSignPage.from_file(str(sample_file))
        report.parse()

        metadata_list = report.get_metadata()
        df = report.get_dataframe()

        # Check groups
        unique_groups = df["組別"].unique()
        assert len(unique_groups) > 0, "Should have at least one group"
        assert len(metadata_list) > 0, "Should have metadata for each group"

        print(f"✓ Found {len(metadata_list)} metadata entries")
        print(f"✓ Found {len(unique_groups)} unique groups")
        print(f"✓ Groups: {list(unique_groups)}")

        # Verify each group has swimmers
        for group in unique_groups:
            group_swimmers = df[df["組別"] == group]
            print(f"  - Group '{group}': {len(group_swimmers)} swimmers")

    def test_metadata_extraction(self):
        """Test 5: Metadata extraction completeness"""
        print("\n" + "=" * 80)
        print("TEST 5: Metadata Extraction")
        print("=" * 80)

        sample_file = Path(__file__).parent / "samples" / "tp-sport-report-sign-id-146.html"

        report = TPSportReportSignPage.from_file(str(sample_file))
        report.parse()

        metadata_list = report.get_metadata()

        for i, metadata in enumerate(metadata_list, 1):
            print(f"\nGroup {i}:")
            print(f"  場次: {metadata.session}")
            print(f"  項目: {metadata.event_name}")
            print(f"  比賽時間: {metadata.competition_time}")
            print(f"  參賽人數: {metadata.participants_info}")
            print(f"  組別: {metadata.group_info}")
            print(f"  大會紀錄: {metadata.record_meet}")
            print(f"  全中運標準: {metadata.record_standard}")

            # Verify required fields
            assert metadata.session, f"Group {i}: Session should not be empty"
            assert metadata.event_name, f"Group {i}: Event name should not be empty"

        print("\n✓ All metadata fields properly extracted")

    def test_column_schema(self):
        """Test 6: Output CSV schema validation"""
        print("\n" + "=" * 80)
        print("TEST 6: Column Schema Validation")
        print("=" * 80)

        sample_file = Path(__file__).parent / "samples" / "tp-sport-report-sign-id-146.html"

        report = TPSportReportSignPage.from_file(str(sample_file))
        report.parse()
        df = report.get_dataframe()

        # Required columns as per spec
        required_columns = [
            "檢錄",
            "組別",
            "水道",
            "單位名稱",
            "姓名",
            "參賽成績",
            "比賽成績",
            "名次",
            "備註",
        ]

        for col in required_columns:
            assert col in df.columns, f"Missing required column: {col}"
            print(f"  ✓ {col}")

        # Additional metadata columns
        metadata_columns = ["場次", "項目"]
        for col in metadata_columns:
            assert col in df.columns, f"Missing metadata column: {col}"
            print(f"  ✓ {col} (metadata)")

        print("\n✓ All required columns present")

    def test_csv_export(self):
        """Test 7: CSV export functionality"""
        print("\n" + "=" * 80)
        print("TEST 7: CSV Export")
        print("=" * 80)

        sample_file = Path(__file__).parent / "samples" / "tp-sport-report-sign-id-146.html"
        output_dir = Path(__file__).parent / "output"
        output_dir.mkdir(exist_ok=True)
        output_file = output_dir / "test_comprehensive_output.csv"

        report = TPSportReportSignPage.from_file(str(sample_file))
        report.parse()
        report.to_csv(str(output_file))

        # Verify file was created
        assert output_file.exists(), "CSV file should be created"

        # Read back and verify
        df_read = pd.read_csv(output_file, encoding="utf-8-sig")
        assert len(df_read) > 0, "CSV should contain data"

        print(f"✓ CSV exported to: {output_file}")
        print(f"✓ CSV contains {len(df_read)} rows")
        print(f"✓ CSV columns: {list(df_read.columns)}")

    def test_error_handling(self):
        """Test 8: Error handling for invalid inputs"""
        print("\n" + "=" * 80)
        print("TEST 8: Error Handling")
        print("=" * 80)

        errors_caught = []

        # Test 1: Parse before calling get_dataframe
        try:
            report = TPSportReportSignPage("<html></html>")
            report.get_dataframe()  # Should fail - parse() not called
            print("  ✗ Should have raised RuntimeError")
        except RuntimeError as e:
            print(f"  ✓ Correctly raised RuntimeError: {str(e)}")
            errors_caught.append("parse_not_called")
        except Exception as e:
            print(f"  ? Unexpected error: {e}")

        # Test 2: Invalid HTML structure
        try:
            report = TPSportReportSignPage("<html><body>No tables</body></html>")
            report.parse()
            print("  ✗ Should have raised ValueError for missing tables")
        except ValueError as e:
            print(f"  ✓ Correctly raised ValueError: {str(e)}")
            errors_caught.append("invalid_html")
        except Exception as e:
            print(f"  ? Unexpected error: {e}")

        print(f"\n✓ Error handling tests passed: {len(errors_caught)}/2")
        assert len(errors_caught) == 2


def run_all_tests():
    """Run all test cases"""
    print("\n" + "=" * 80)
    print("COMPREHENSIVE TEST SUITE FOR TPSportReportSignPage")
    print("=" * 80)

    test_suite = TestTPSportReportSignPage()

    tests = [
        ("Basic Parsing", test_suite.test_basic_parsing),
        ("Empty Rows Handling", test_suite.test_empty_rows_handling),
        ("Time Field Fallback", test_suite.test_time_field_fallback),
        ("Multiple Groups", test_suite.test_multiple_groups),
        ("Metadata Extraction", test_suite.test_metadata_extraction),
        ("Column Schema", test_suite.test_column_schema),
        ("CSV Export", test_suite.test_csv_export),
        ("Error Handling", test_suite.test_error_handling),
    ]

    results = []
    for name, test_func in tests:
        try:
            test_func()
            results.append((name, True))
        except Exception as e:
            print(f"\n✗ Test '{name}' crashed: {e}")
            import traceback

            traceback.print_exc()
            results.append((name, False))

    # Summary
    print("\n" + "=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status}: {name}")

    print(f"\nTotal: {passed}/{total} tests passed ({passed/total*100:.1f}%)")
    print("=" * 80)

    return passed == total


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
