"""Test cases for config loader and auto-detection functionality."""

import pytest
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from octopus_cli.config import load_config, detect_config_type, MergeConfig, PersonalRecordsConfig
from octopus_cli.config.exceptions import (
    ConfigNotFoundError,
    ConfigSchemaError
)


class TestDetectConfigType:
    """Test detect_config_type function."""

    def test_detect_merge_config(self):
        """Detect merge configuration type."""
        fixture_path = Path(__file__).parent / "fixtures" / "config" / "valid_merge_config.json"

        config_type = detect_config_type(str(fixture_path))

        assert config_type == "merge"

    def test_detect_personal_records_config(self):
        """Detect personal records configuration type."""
        fixture_path = Path(__file__).parent / "fixtures" / "config" / "valid_personal_records_config.json"

        config_type = detect_config_type(str(fixture_path))

        assert config_type == "personal_records"

    def test_detect_nonexistent_file_raises_error(self):
        """Detecting non-existent file should raise ConfigNotFoundError."""
        with pytest.raises(ConfigNotFoundError):
            detect_config_type("/nonexistent/config.json")

    def test_detect_invalid_json_raises_error(self):
        """Detecting invalid JSON should raise ConfigSchemaError."""
        fixture_path = Path(__file__).parent / "fixtures" / "config" / "invalid_json.json"

        with pytest.raises(ConfigSchemaError):
            detect_config_type(str(fixture_path))

    def test_detect_ambiguous_config_raises_error(self):
        """Detecting config without clear type markers should raise error."""
        fixture_path = Path(__file__).parent / "fixtures" / "config" / "missing_merge_section.json"

        with pytest.raises(ConfigSchemaError) as exc_info:
            detect_config_type(str(fixture_path))

        assert "unable to determine" in str(exc_info.value).lower()

    def test_detect_with_tournaments_section(self):
        """Config with 'tournaments' section should be detected as personal_records."""
        config_path = Path(__file__).parent / "fixtures" / "config" / "invalid_date_format.json"

        # This file has tournaments section, so type detection should work
        # even though the date format is invalid
        config_type = detect_config_type(str(config_path))

        assert config_type == "personal_records"


class TestLoadConfig:
    """Test load_config auto-detection function."""

    def test_load_merge_config_auto_detect(self):
        """Auto-detect and load MergeConfig."""
        fixture_path = Path(__file__).parent / "fixtures" / "config" / "valid_merge_config.json"

        config = load_config(str(fixture_path))

        assert isinstance(config, MergeConfig)
        assert config.merge.name == "測試賽事"
        assert config.merge.glob_csv == "*.csv"

    def test_load_personal_records_config_auto_detect(self):
        """Auto-detect and load PersonalRecordsConfig."""
        fixture_path = Path(__file__).parent / "fixtures" / "config" / "valid_personal_records_config.json"

        config = load_config(str(fixture_path))

        assert isinstance(config, PersonalRecordsConfig)
        assert len(config.tournaments) == 2
        assert "pb" in config.records
        assert "測試學校A" in config.report

    def test_load_nonexistent_file_raises_error(self):
        """Loading non-existent file should raise ConfigNotFoundError."""
        with pytest.raises(ConfigNotFoundError) as exc_info:
            load_config("/nonexistent/config.json")

        assert "/nonexistent/config.json" in str(exc_info.value)

    def test_load_invalid_json_raises_error(self):
        """Loading invalid JSON should raise ConfigSchemaError."""
        fixture_path = Path(__file__).parent / "fixtures" / "config" / "invalid_json.json"

        with pytest.raises(ConfigSchemaError) as exc_info:
            load_config(str(fixture_path))

        assert "json" in str(exc_info.value).lower()

    def test_load_ambiguous_config_raises_error(self):
        """Loading config without type markers should raise error."""
        fixture_path = Path(__file__).parent / "fixtures" / "config" / "missing_merge_section.json"

        with pytest.raises(ConfigSchemaError) as exc_info:
            load_config(str(fixture_path))

        assert "unable to determine" in str(exc_info.value).lower()

    def test_load_validates_after_detection(self):
        """load_config should validate after detecting type."""
        fixture_path = Path(__file__).parent / "fixtures" / "config" / "invalid_date_format.json"

        # This should detect type correctly but fail validation
        with pytest.raises(Exception):  # Could be ConfigValidationError
            load_config(str(fixture_path))


class TestLoadConfigIntegration:
    """Integration tests with real config files."""

    def test_auto_detect_merge_config(self):
        """Auto-detect the example merge config file."""
        config = load_config(str(Path(__file__).parent.parent / "examples" / "merge" / "config.json"))
        assert isinstance(config, MergeConfig)
        assert config.merge is not None
        assert config.merge.name

    def test_auto_detect_personal_records_config(self):
        """Auto-detect the example personal records config file."""
        config = load_config(str(Path(__file__).parent.parent / "examples" / "personal-records" / "config.json"))
        assert isinstance(config, PersonalRecordsConfig)
        assert len(config.tournaments) > 0
