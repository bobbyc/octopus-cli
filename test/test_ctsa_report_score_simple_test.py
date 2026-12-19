"""
Simple test runner for CTSAReportScorePage without pytest dependency.
"""

import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from octopus_cli.crawler.ctsa_report_page import CTSAReportScorePage, EventMetadata, SwimmerResult


def test_parse_sample_html():
    """Test parsing the sample HTML file."""
    print("\n" + "="*70)
    print("Testing CTSA Report Page Parser")
    print("="*70)

    # Load sample HTML
    sample_path = Path(__file__).parent / "samples" / "ctsa-report-score-id-2870.html"
    print(f"\n1. Loading HTML from: {sample_path}")

    report = CTSAReportScorePage.from_file(str(sample_path))
    print("   ✓ HTML loaded successfully")

    # Parse
    print("\n2. Parsing HTML...")
    report.parse()
    print("   ✓ Parsing completed")

    # Check metadata
    print("\n3. Testing metadata extraction:")
    metadata = report.get_metadata()
    print(f"   Event Number: {metadata.event_index}")
    print(f"   Age Level: {metadata.age_level}")
    print(f"   Event Name: {metadata.event_name}")
    print(f"   Match Type: {metadata.match_type}")
    print(f"   Date: {metadata.date}")
    print(f"   Meet Record: {metadata.record_meet}")
    print(f"   National Record: {metadata.record_national}")

    assert metadata.event_index == "1"
    assert metadata.age_level == "11 & 12歲級女子組"
    assert metadata.event_name == "400公尺混合式"
    assert metadata.match_type == "計時決賽"
    assert metadata.date == "114/09/26"
    assert metadata.record_meet == "05:17.82"
    assert metadata.record_national == "04:40.21"
    print("   ✓ All metadata assertions passed")

    # Check results
    print("\n4. Testing swimmer results extraction:")
    df = report.get_dataframe()
    print(f"   Total swimmers: {len(df)}")

    assert len(df) == 8
    print("   ✓ Correct number of swimmers")

    # Check first swimmer
    first = df.iloc[0]
    print(f"\n5. Testing first swimmer details:")
    print(f"   Name: {first['姓名']}")
    print(f"   Team: {first['單位名稱']}")
    print(f"   Time: {first['比賽成績']}")
    print(f"   Rank: {first['名次']}")
    print(f"   Group: {first['組別']}, Lane: {first['水道']}")

    assert first['姓名'] == "吳名虛"
    assert first['單位名稱'] == "臺北範例77國中"
    assert first['比賽成績'] == "05:40.91"
    assert first['名次'] == 1
    assert first['組別'] == 1
    assert first['水道'] == 4
    print("   ✓ First swimmer data correct")

    # Check last swimmer (edge case)
    last = df.iloc[7]
    print(f"\n6. Testing last swimmer (overtime case):")
    print(f"   Name: {last['姓名']}")
    print(f"   Team: {last['單位名稱']}")
    print(f"   Time: '{last['比賽成績']}'")
    print(f"   Rank: {last['名次']}")
    print(f"   Notes: {last['備註']}")

    assert last['姓名'] == "劉虛假"
    assert last['單位名稱'] == "範例33國中"
    assert last['比賽成績'] == ""
    # Check rank is either empty string or NaN
    import pandas as pd
    assert (last['名次'] == "" or pd.isna(last['名次']))
    assert last['備註'] == "逾時"
    print("   ✓ Edge case handled correctly")

    # Test DataFrame conversion
    print("\n7. Testing DataFrame conversion:")
    df = report.get_dataframe()
    print(f"   Shape: {df.shape}")
    print(f"   Columns: {list(df.columns)}")

    expected_columns = [
        "組別", "水道", "單位名稱", "姓名", "比賽成績",
        "名次", "積分", "備註", "項次", "歲級", "項目", "賽制"
    ]
    assert list(df.columns) == expected_columns
    assert len(df) == 8
    print("   ✓ DataFrame schema correct")

    # Print sample rows
    print("\n8. Sample DataFrame rows:")
    print(df.head(3).to_string())

    # Test CSV export
    print("\n9. Testing CSV export:")
    output_path = Path(__file__).parent / "samples" / "ctsa-report-score-id-2870.csv"
    report.to_csv(str(output_path))
    print(f"   CSV saved to: {output_path}")

    assert output_path.exists()
    print("   ✓ CSV file created")

    # Verify CSV content
    import pandas as pd
    loaded_df = pd.read_csv(output_path, encoding='utf-8-sig')
    assert len(loaded_df) == 8
    assert list(loaded_df.columns) == expected_columns
    print("   ✓ CSV content verified")

    print("\n" + "="*70)
    print("ALL TESTS PASSED! ✓")
    print("="*70)

    # Show CSV preview
    print("\n10. CSV Output Preview:")
    print(loaded_df.to_string())

    # pytest expects tests to return None
    return None


if __name__ == "__main__":
    try:
        test_parse_sample_html()
        print("\n✅ Test suite completed successfully!\n")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}\n")
        import traceback
        traceback.print_exc()
        sys.exit(1)
