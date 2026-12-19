"""
Test suite for CTSA Report Page Parser

This module contains comprehensive unit and integration tests for the
CTSAReportScorePage parser class.
"""

import pytest
import pandas as pd
from pathlib import Path
import sys

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from octopus_cli.crawler.ctsa_report_page import CTSAReportScorePage, EventMetadata, SwimmerResult


# Fixtures

@pytest.fixture
def sample_html_path():
    """Path to sample HTML file."""
    return Path(__file__).parent / "samples" / "ctsa-report-score-id-2870.html"


@pytest.fixture
def sample_html_content(sample_html_path):
    """Load sample HTML content."""
    with open(sample_html_path, 'r', encoding='utf-8') as f:
        return f.read()


@pytest.fixture
def parsed_report(sample_html_content):
    """Fully parsed report instance."""
    return CTSAReportScorePage(sample_html_content).parse()


# Test Data Classes

class TestEventMetadata:
    """Tests for EventMetadata dataclass."""

    def test_metadata_creation(self):
        """Test creating EventMetadata instance."""
        metadata = EventMetadata(
            event_index="1",
            age_level="11 & 12歲級女子組",
            event_name="400公尺混合式",
            match_type="計時決賽",
            date="114/09/26",
            record_meet="05:17.82",
            record_national="04:40.21"
        )

        assert metadata.event_index == "1"
        assert metadata.age_level == "11 & 12歲級女子組"
        assert metadata.event_name == "400公尺混合式"
        assert metadata.match_type == "計時決賽"
        assert metadata.date == "114/09/26"
        assert metadata.record_meet == "05:17.82"
        assert metadata.record_national == "04:40.21"

    def test_metadata_optional_fields(self):
        """Test EventMetadata with optional fields as None."""
        metadata = EventMetadata(
            event_index="1",
            age_level="11 & 12歲級女子組",
            event_name="400公尺混合式"
        )

        assert metadata.match_type is None
        assert metadata.date is None
        assert metadata.record_meet is None
        assert metadata.record_national is None

    def test_metadata_to_dict(self):
        """Test converting EventMetadata to dictionary."""
        metadata = EventMetadata(
            event_index="1",
            age_level="11 & 12歲級女子組",
            event_name="400公尺混合式",
            match_type="計時決賽"
        )

        result = metadata.to_dict()

        assert isinstance(result, dict)
        assert result['event_index'] == "1"
        assert result['age_level'] == "11 & 12歲級女子組"
        assert result['event_name'] == "400公尺混合式"
        assert result['match_type'] == "計時決賽"


class TestSwimmerResult:
    """Tests for SwimmerResult dataclass."""

    def test_result_creation(self):
        """Test creating SwimmerResult instance."""
        result = SwimmerResult(
            group=1,
            lane=4,
            team="臺北範例77國中",
            name="吳名虛",
            time="05:40.91",
            rank=1,
            points=0,
            notes=""
        )

        assert result.group == 1
        assert result.lane == 4
        assert result.team == "臺北範例77國中"
        assert result.name == "吳名虛"
        assert result.time == "05:40.91"
        assert result.rank == 1
        assert result.points == 0
        assert result.notes == ""

    def test_result_with_missing_time(self):
        """Test SwimmerResult with empty time."""
        result = SwimmerResult(
            group=1,
            lane=8,
            team="範例33國中",
            name="劉虛假",
            time="",
            rank=None,
            points=0,
            notes="逾時"
        )

        assert result.time == ""
        assert result.rank is None
        assert result.notes == "逾時"

    def test_result_default_values(self):
        """Test SwimmerResult default values."""
        result = SwimmerResult(
            group=1,
            lane=4,
            team="臺北範例77國中",
            name="吳名虛",
            time="05:40.91"
        )

        assert result.rank is None
        assert result.points == 0
        assert result.notes == ""

    def test_result_to_dict(self):
        """Test converting SwimmerResult to dictionary."""
        result = SwimmerResult(
            group=1,
            lane=4,
            team="臺北範例77國中",
            name="吳名虛",
            time="05:40.91",
            rank=1
        )

        result_dict = result.to_dict()

        assert isinstance(result_dict, dict)
        assert result_dict['group'] == 1
        assert result_dict['lane'] == 4
        assert result_dict['team'] == "臺北範例77國中"
        assert result_dict['name'] == "吳名虛"
        assert result_dict['time'] == "05:40.91"
        assert result_dict['rank'] == 1


# Test CTSAReportScorePage Class

class TestCTSAReportScorePageInitialization:
    """Tests for CTSAReportScorePage initialization."""

    def test_initialization(self, sample_html_content):
        """Test parser initialization."""
        report = CTSAReportScorePage(sample_html_content)

        assert report.html_content == sample_html_content
        assert report.soup is None
        assert report.metadata is None
        assert report._df_results is None
        assert report._tables == []

    def test_from_file_factory(self, sample_html_path):
        """Test creating parser from file."""
        report = CTSAReportScorePage.from_file(str(sample_html_path))

        assert report.html_content is not None
        assert len(report.html_content) > 0
        assert isinstance(report, CTSAReportScorePage)

    def test_from_file_nonexistent(self):
        """Test from_file with nonexistent file."""
        with pytest.raises(FileNotFoundError):
            CTSAReportScorePage.from_file("nonexistent.html")

    def test_repr_unparsed(self, sample_html_content):
        """Test string representation before parsing."""
        report = CTSAReportScorePage(sample_html_content)
        assert repr(report) == "CTSAReportScorePage(unparsed)"

    def test_repr_parsed(self, parsed_report):
        """Test string representation after parsing."""
        repr_str = repr(parsed_report)
        assert "CTSAReportScorePage" in repr_str
        assert "400公尺混合式" in repr_str
        assert "results=8" in repr_str


class TestCTSAReportScorePageParsing:
    """Tests for CTSAReportScorePage parsing methods."""

    def test_parse_html(self, sample_html_content):
        """Test HTML parsing step."""
        report = CTSAReportScorePage(sample_html_content)
        report._parse_html()

        assert report.soup is not None
        assert len(report._tables) >= 2

    def test_parse_insufficient_tables(self):
        """Test parsing HTML with insufficient tables."""
        html = "<html><body><table></table></body></html>"
        report = CTSAReportScorePage(html)

        with pytest.raises(ValueError, match="Expected at least 2 tables"):
            report._parse_html()

    def test_parse_metadata(self, sample_html_content):
        """Test metadata parsing."""
        report = CTSAReportScorePage(sample_html_content)
        report._parse_html()
        report._parse_metadata()

        assert report.metadata is not None
        assert report.metadata.event_index == "1"
        assert report.metadata.age_level == "11 & 12歲級女子組"
        assert report.metadata.event_name == "400公尺混合式"
        assert report.metadata.match_type == "計時決賽"
        assert report.metadata.date == "114/09/26"
        assert report.metadata.record_meet == "05:17.82"
        assert report.metadata.record_national == "04:40.21"

    def test_parse_results(self, sample_html_content):
        """Test results parsing."""
        report = CTSAReportScorePage(sample_html_content)
        report._parse_html()
        report._parse_metadata()
        report._parse_results()

        assert len(report.get_dataframe()) == 8

    def test_parse_results_first_swimmer(self, parsed_report):
        """Test first swimmer result details."""
        first = parsed_report.get_dataframe().iloc[0]

        assert first.組別 == 1
        assert first.水道 == 4
        assert first.單位名稱 == "臺北範例77國中"
        assert first.姓名 == "吳名虛"
        assert first.比賽成績 == "05:40.91"
        assert first.名次 == 1
        assert first.積分 == 0
        assert first.備註 == ""

    def test_parse_results_last_swimmer(self, parsed_report):
        """Test last swimmer result (overtime case)."""
        last = parsed_report.get_dataframe().iloc[7]

        assert last.組別 == 1
        assert last.水道 == 8
        assert last.單位名稱 == "範例33國中"
        assert last.姓名 == "劉虛假"
        assert last.比賽成績 == ""
        assert last.名次 == ""
        assert last.備註 == "逾時"

    def test_parse_method_chaining(self, sample_html_content):
        """Test parse() method returns self for chaining."""
        report = CTSAReportScorePage(sample_html_content).parse()

        assert isinstance(report, CTSAReportScorePage)
        assert report.metadata is not None
        assert len(report.get_dataframe()) > 0

    def test_parse_results_count(self, parsed_report):
        """Test correct number of results parsed."""
        assert len(parsed_report.get_dataframe()) == 8

    def test_parse_results_order(self, parsed_report):
        """Test results are in correct order by rank."""
        ranks = [r.名次 for r in parsed_report.get_dataframe().itertuples()]
        assert ranks == [1, 2, 3, 4, 5, 6, 7, ""]


class TestCTSAReportScorePageAccessors:
    """Tests for CTSAReportScorePage accessor methods."""

    def test_get_metadata_before_parse(self, sample_html_content):
        """Test get_metadata before parsing raises error."""
        report = CTSAReportScorePage(sample_html_content)

        with pytest.raises(RuntimeError, match="Must call parse"):
            report.get_metadata()

    def test_get_metadata_after_parse(self, parsed_report):
        """Test get_metadata after parsing."""
        metadata = parsed_report.get_metadata()

        assert isinstance(metadata, EventMetadata)
        assert metadata.event_index == "1"

    def test_get_results_before_parse(self, sample_html_content):
        """Test get_results before parsing raises error."""
        report = CTSAReportScorePage(sample_html_content)

        with pytest.raises(RuntimeError, match="Must call parse"):
            report.get_dataframe()

    def test_get_results_after_parse(self, parsed_report):
        """Test get_results after parsing."""
        results = parsed_report.get_dataframe()

        assert isinstance(results, pd.DataFrame)
        assert len(results) == 8


class TestCTSAReportScorePageDataFrame:
    """Tests for DataFrame conversion."""

    def test_to_dataframe_before_parse(self, sample_html_content):
        """Test to_dataframe before parsing raises error."""
        report = CTSAReportScorePage(sample_html_content)

        with pytest.raises(RuntimeError, match="Must call parse"):
            report.get_dataframe()

    def test_to_dataframe_schema(self, parsed_report):
        """Test DataFrame has correct column schema."""
        df = parsed_report.get_dataframe()

        expected_columns = [
            "組別", "水道", "單位名稱", "姓名", "比賽成績",
            "名次", "積分", "備註", "項次", "歲級", "項目", "賽制"
        ]

        assert list(df.columns) == expected_columns

    def test_to_dataframe_row_count(self, parsed_report):
        """Test DataFrame has correct number of rows."""
        df = parsed_report.get_dataframe()
        assert len(df) == 8

    def test_to_dataframe_first_row(self, parsed_report):
        """Test first row values in DataFrame."""
        df = parsed_report.get_dataframe()
        first_row = df.iloc[0]

        assert first_row["組別"] == 1
        assert first_row["水道"] == 4
        assert first_row["單位名稱"] == "臺北範例77國中"
        assert first_row["姓名"] == "吳名虛"
        assert first_row["比賽成績"] == "05:40.91"
        assert first_row["名次"] == 1
        assert first_row["積分"] == 0
        assert first_row["備註"] == ""
        assert first_row["項次"] == "1"
        assert first_row["歲級"] == "11 & 12歲級女子組"
        assert first_row["項目"] == "400公尺混合式"

    def test_to_dataframe_empty_time_row(self, parsed_report):
        """Test row with empty time (overtime)."""
        df = parsed_report.get_dataframe()
        last_row = df.iloc[7]

        assert last_row["比賽成績"] == ""
        assert last_row["名次"] == ""
        assert last_row["備註"] == "逾時"

    def test_to_dataframe_metadata_propagation(self, parsed_report):
        """Test metadata is propagated to all rows."""
        df = parsed_report.get_dataframe()

        assert all(df["項次"] == "1")
        assert all(df["歲級"] == "11 & 12歲級女子組")
        assert all(df["項目"] == "400公尺混合式")


class TestCTSAReportScorePageCSV:
    """Tests for CSV export functionality."""

    def test_to_csv_creates_file(self, parsed_report, tmp_path):
        """Test CSV file is created."""
        output_path = tmp_path / "output.csv"
        parsed_report.to_csv(str(output_path))

        assert output_path.exists()

    def test_to_csv_content(self, parsed_report, tmp_path):
        """Test CSV file contains correct data."""
        output_path = tmp_path / "output.csv"
        parsed_report.to_csv(str(output_path))

        df = pd.read_csv(output_path, encoding='utf-8-sig')

        assert len(df) == 8
        assert list(df.columns) == [
            "組別", "水道", "單位名稱", "姓名", "比賽成績",
            "名次", "積分", "備註", "項次", "歲級", "項目", "賽制"
        ]

    def test_to_csv_default_encoding(self, parsed_report, tmp_path):
        """Test CSV uses utf-8-sig encoding by default."""
        output_path = tmp_path / "output.csv"
        parsed_report.to_csv(str(output_path))

        # Read with utf-8-sig to verify BOM
        with open(output_path, 'r', encoding='utf-8-sig') as f:
            content = f.read()
            assert "姓名" in content

    def test_to_csv_no_index(self, parsed_report, tmp_path):
        """Test CSV doesn't include index by default."""
        output_path = tmp_path / "output.csv"
        parsed_report.to_csv(str(output_path))

        df = pd.read_csv(output_path, encoding='utf-8-sig')
        # If index was included, there would be an "Unnamed: 0" column
        assert "Unnamed: 0" not in df.columns

    def test_to_csv_custom_kwargs(self, parsed_report, tmp_path):
        """Test CSV with custom kwargs."""
        output_path = tmp_path / "output.csv"
        parsed_report.to_csv(str(output_path), sep='\t', encoding='utf-8')

        # Read with tab separator
        df = pd.read_csv(output_path, sep='\t', encoding='utf-8')
        assert len(df) == 8

    def test_to_csv_roundtrip(self, parsed_report, tmp_path):
        """Test writing and reading CSV produces same data."""
        output_path = tmp_path / "output.csv"
        original_df = parsed_report.get_dataframe()
        parsed_report.to_csv(str(output_path))

        loaded_df = pd.read_csv(output_path, encoding='utf-8-sig')

        # Compare shape
        assert original_df.shape == loaded_df.shape

        # Compare first row data
        assert original_df.iloc[0]["姓名"] == loaded_df.iloc[0]["姓名"]
        assert original_df.iloc[0]["比賽成績"] == loaded_df.iloc[0]["比賽成績"]


class TestIntegration:
    """Integration tests for full workflow."""

    def test_full_parse_workflow(self, sample_html_path):
        """Test complete parsing workflow from file to CSV."""
        report = CTSAReportScorePage.from_file(str(sample_html_path))
        report.parse()

        metadata = report.get_metadata()
        results = report.get_dataframe()
        df = report.get_dataframe()

        assert metadata.event_index == "1"
        assert len(results) == 8
        assert len(df) == 8
        assert all(df["項目"] == "400公尺混合式")

    def test_fluent_interface(self, sample_html_path, tmp_path):
        """Test fluent interface workflow."""
        output_path = tmp_path / "output.csv"

        # Chain all methods
        CTSAReportScorePage.from_file(str(sample_html_path)).parse().to_csv(str(output_path))

        assert output_path.exists()
        df = pd.read_csv(output_path, encoding='utf-8-sig')
        assert len(df) == 8


class TestEdgeCases:
    """Tests for edge cases and error handling."""

    def test_missing_swimmer_time(self, parsed_report):
        """Test handling of missing swimmer time."""
        df = parsed_report.get_dataframe()
        last_result = df.iloc[7]

        assert last_result.比賽成績 == ""
        assert last_result.名次 == ""

    def test_overtime_disqualification(self, parsed_report):
        """Test handling of overtime (逾時) note."""
        df = parsed_report.get_dataframe()
        last_result = df.iloc[7]

        assert last_result.備註 == "逾時"
        assert last_result.比賽成績 == ""

    def test_empty_notes_field(self, parsed_report):
        """Test most swimmers have empty notes."""
        df = parsed_report.get_dataframe()
        empty_notes_count = sum(1 for r in df.itertuples() if r.備註 == "")

        assert empty_notes_count == 7

    def test_all_swimmers_same_group(self, parsed_report):
        """Test all swimmers are in group 1."""
        df = parsed_report.get_dataframe()
        groups = [r.組別 for r in df.itertuples()]

        assert all(g == 1 for g in groups)

    def test_lane_numbers_unique(self, parsed_report):
        """Test all lane numbers are different."""
        df = parsed_report.get_dataframe()
        lanes = [r.水道 for r in df.itertuples()]

        assert len(lanes) == len(set(lanes))  # All unique

    def test_zero_points_for_all(self, parsed_report):
        """Test all swimmers have 0 points."""
        df = parsed_report.get_dataframe()
        points = [r.積分 for r in df.itertuples()]

        assert all(p == 0 for p in points)


# Run tests with pytest
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
