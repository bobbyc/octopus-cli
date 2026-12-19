"""Test cases for MergeConfig and MergeSettings classes."""

import pytest
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from octopus_cli.config import MergeConfig, MergeSettings
from octopus_cli.config.exceptions import (
    ConfigNotFoundError,
    ConfigValidationError,
    ConfigSchemaError
)


class TestMergeSettings:
    """Test MergeSettings dataclass."""

    def test_create_valid_merge_settings(self):
        """Create MergeSettings with all required fields."""
        settings = MergeSettings(
            name="測試賽事",
            glob_csv="*.csv",
            output_dir="output",
            columns=["名次", "姓名", "成績"]
        )

        assert settings.name == "測試賽事"
        assert settings.glob_csv == "*.csv"
        assert settings.output_dir == "output"
        assert settings.columns == ["名次", "姓名", "成績"]
        assert settings.tour_name_pattern is None
        assert settings.team_filter == {}

    def test_create_with_optional_fields(self):
        """Create MergeSettings with optional fields."""
        settings = MergeSettings(
            name="測試",
            glob_csv="*.csv",
            output_dir="out",
            columns=["col1"],
            tour_name_pattern=r"\.csv$",
            team_filter={"key": ["value1", "value2"]}
        )

        assert settings.tour_name_pattern == r"\.csv$"
        assert settings.team_filter == {"key": ["value1", "value2"]}

    def test_empty_name_raises_error(self):
        """Empty name should raise ConfigValidationError."""
        with pytest.raises(ConfigValidationError) as exc_info:
            MergeSettings(
                name="",
                glob_csv="*.csv",
                output_dir="out",
                columns=["col1"]
            )

        assert "name" in str(exc_info.value).lower()

    def test_empty_glob_csv_raises_error(self):
        """Empty glob_csv should raise ConfigValidationError."""
        with pytest.raises(ConfigValidationError) as exc_info:
            MergeSettings(
                name="test",
                glob_csv="",
                output_dir="out",
                columns=["col1"]
            )

        assert "glob_csv" in str(exc_info.value).lower()

    def test_empty_output_dir_raises_error(self):
        """Empty output_dir should raise ConfigValidationError."""
        with pytest.raises(ConfigValidationError) as exc_info:
            MergeSettings(
                name="test",
                glob_csv="*.csv",
                output_dir="",
                columns=["col1"]
            )

        assert "output_dir" in str(exc_info.value).lower()

    def test_empty_columns_raises_error(self):
        """Empty columns list should raise ConfigValidationError."""
        with pytest.raises(ConfigValidationError) as exc_info:
            MergeSettings(
                name="test",
                glob_csv="*.csv",
                output_dir="out",
                columns=[]
            )

        assert "columns" in str(exc_info.value).lower()

    def test_invalid_columns_type_raises_error(self):
        """Non-list columns should raise ConfigValidationError."""
        with pytest.raises(ConfigValidationError) as exc_info:
            MergeSettings(
                name="test",
                glob_csv="*.csv",
                output_dir="out",
                columns="not a list"
            )

        assert "columns" in str(exc_info.value).lower()

    def test_invalid_team_filter_type_raises_error(self):
        """Non-dict team_filter should raise ConfigValidationError."""
        with pytest.raises(ConfigValidationError) as exc_info:
            MergeSettings(
                name="test",
                glob_csv="*.csv",
                output_dir="out",
                columns=["col1"],
                team_filter="not a dict"
            )

        assert "team_filter" in str(exc_info.value).lower()

    def test_team_filter_with_non_list_value_raises_error(self):
        """Team filter with non-list values should raise error."""
        with pytest.raises(ConfigValidationError) as exc_info:
            MergeSettings(
                name="test",
                glob_csv="*.csv",
                output_dir="out",
                columns=["col1"],
                team_filter={"key": "not a list"}
            )

        assert "team_filter" in str(exc_info.value).lower()


class TestMergeConfig:
    """Test MergeConfig class."""

    def test_create_from_dict_valid(self):
        """Create MergeConfig from valid dictionary."""
        data = {
            "cache": True,
            "cache_dir": "test_cache",
            "merge": {
                "name": "測試",
                "glob_csv": "*.csv",
                "output_dir": "output",
                "columns": ["名次", "姓名"]
            }
        }

        config = MergeConfig.from_dict(data)

        assert config.cache is True
        assert config.cache_dir == "test_cache"
        assert config.merge.name == "測試"
        assert config.merge.glob_csv == "*.csv"

    def test_create_from_dict_with_defaults(self):
        """Create MergeConfig with default values."""
        data = {
            "merge": {
                "name": "test",
                "glob_csv": "*.csv",
                "output_dir": "out",
                "columns": ["col1"]
            }
        }

        config = MergeConfig.from_dict(data)

        assert config.cache is False  # Default
        assert config.cache_dir == "cache"  # Default

    def test_missing_merge_section_raises_error(self):
        """Missing 'merge' section should raise ConfigSchemaError."""
        data = {
            "cache": False,
            "cache_dir": "cache"
        }

        with pytest.raises(ConfigSchemaError) as exc_info:
            MergeConfig.from_dict(data)

        assert "merge" in str(exc_info.value).lower()

    def test_merge_section_not_dict_raises_error(self):
        """'merge' section as non-dict should raise ConfigSchemaError."""
        data = {
            "cache": False,
            "merge": "not a dict"
        }

        with pytest.raises(ConfigSchemaError) as exc_info:
            MergeConfig.from_dict(data)

        assert "merge" in str(exc_info.value).lower()

    def test_from_file_valid(self):
        """Load MergeConfig from valid JSON file."""
        fixture_path = Path(__file__).parent / "fixtures" / "config" / "valid_merge_config.json"

        config = MergeConfig.from_file(str(fixture_path))

        assert config.cache is False
        assert config.cache_dir == "cache"
        assert config.merge.name == "測試賽事"
        assert config.merge.glob_csv == "*.csv"
        assert config.merge.output_dir == "output"
        assert len(config.merge.columns) == 8
        assert config.merge.tour_name_pattern == r"\.csv$"
        assert "測試隊" in config.merge.team_filter

    def test_from_file_not_found_raises_error(self):
        """Loading non-existent file should raise ConfigNotFoundError."""
        with pytest.raises(ConfigNotFoundError) as exc_info:
            MergeConfig.from_file("/nonexistent/config.json")

        assert "/nonexistent/config.json" in str(exc_info.value)

    def test_from_file_invalid_json_raises_error(self):
        """Loading invalid JSON should raise ConfigSchemaError."""
        fixture_path = Path(__file__).parent / "fixtures" / "config" / "invalid_json.json"

        with pytest.raises(ConfigSchemaError) as exc_info:
            MergeConfig.from_file(str(fixture_path))

        assert "json" in str(exc_info.value).lower()

    def test_from_file_missing_merge_section_raises_error(self):
        """Loading config without merge section should raise error."""
        fixture_path = Path(__file__).parent / "fixtures" / "config" / "missing_merge_section.json"

        with pytest.raises(ConfigSchemaError) as exc_info:
            MergeConfig.from_file(str(fixture_path))

        assert "merge" in str(exc_info.value).lower()

    def test_team_filter_with_multiple_entries(self):
        """Team filter can have multiple filter keys."""
        data = {
            "merge": {
                "name": "test",
                "glob_csv": "*.csv",
                "output_dir": "out",
                "columns": ["col1"],
                "team_filter": {
                    "filter1": ["team1", "team2"],
                    "filter2": ["team3", "team4"]
                }
            }
        }

        config = MergeConfig.from_dict(data)

        assert len(config.merge.team_filter) == 2
        assert "filter1" in config.merge.team_filter
        assert "filter2" in config.merge.team_filter

    def test_all_standard_columns_present(self):
        """Verify standard column names are preserved."""
        fixture_path = Path(__file__).parent / "fixtures" / "config" / "valid_merge_config.json"
        config = MergeConfig.from_file(str(fixture_path))

        expected_columns = ["名次", "歲級", "項目", "姓名", "單位名稱", "比賽成績", "備註", "賽事"]
        assert config.merge.columns == expected_columns


class TestMergeConfigIntegration:
    """Integration tests with real config files."""

    def test_load_example_merge_config(self):
        """Load the example merge config.json."""
        config = MergeConfig.from_file(str(Path(__file__).parent.parent / "examples" / "merge" / "config.json"))

        assert config.merge.name == "Example Meet"
        assert config.merge.glob_csv
        assert config.merge.output_dir
        assert len(config.merge.columns) > 0
        assert len(config.merge.team_filter) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
