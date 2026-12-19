"""Test cases for PersonalRecordsConfig and related classes."""

import pytest
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from octopus_cli.config import (
    PersonalRecordsConfig,
    TournamentInfo,
    PersonalBestSettings,
    TeamReportSettings
)
from octopus_cli.config.exceptions import (
    ConfigNotFoundError,
    ConfigValidationError,
    ConfigSchemaError
)


class TestTournamentInfo:
    """Test TournamentInfo dataclass."""

    def test_create_valid_tournament_info(self):
        """Create TournamentInfo with valid date."""
        info = TournamentInfo(date="2025-01-15")
        assert info.date == "2025-01-15"

    def test_invalid_date_format_raises_error(self):
        """Invalid date format should raise ConfigValidationError."""
        with pytest.raises(ConfigValidationError) as exc_info:
            TournamentInfo(date="2025/01/15")

        assert "date" in str(exc_info.value).lower()

    def test_empty_date_raises_error(self):
        """Empty date should raise ConfigValidationError."""
        with pytest.raises(ConfigValidationError) as exc_info:
            TournamentInfo(date="")

        assert "date" in str(exc_info.value).lower()

    def test_various_valid_date_formats(self):
        """Test various valid YYYY-MM-DD dates."""
        valid_dates = [
            "2025-01-01",
            "2025-12-31",
            "2024-02-29",  # Leap year
        ]

        for date in valid_dates:
            info = TournamentInfo(date=date)
            assert info.date == date

    def test_invalid_dates(self):
        """Test various invalid date formats."""
        invalid_dates = [
            "25-01-15",      # Wrong year format
            "2025-1-15",     # Missing leading zero
            "2025-01-32",    # Invalid day
            "2025-13-01",    # Invalid month
            "invalid",       # Not a date
        ]

        for date in invalid_dates:
            with pytest.raises(ConfigValidationError):
                TournamentInfo(date=date)


class TestPersonalBestSettings:
    """Test PersonalBestSettings dataclass."""

    def test_create_valid_personal_best_settings(self):
        """Create PersonalBestSettings with all required fields."""
        settings = PersonalBestSettings(
            generate_report=True,
            lookup_csv=["file1.csv", "file2.csv"],
            included_teams=["team1", "team2"],
            report_html="template.html",
            report_css="style.css",
            report_banner="banner.png",
            report_dir="reports"
        )

        assert settings.generate_report is True
        assert settings.lookup_csv == ["file1.csv", "file2.csv"]
        assert settings.included_teams == ["team1", "team2"]
        assert settings.report_html == "template.html"
        assert settings.report_css == "style.css"
        assert settings.report_banner == "banner.png"
        assert settings.report_dir == "reports"

    def test_empty_lookup_csv_raises_error(self):
        """Empty lookup_csv list should raise ConfigValidationError."""
        with pytest.raises(ConfigValidationError) as exc_info:
            PersonalBestSettings(
                generate_report=True,
                lookup_csv=[],
                included_teams=["team1"],
                report_html="template.html",
                report_css="style.css",
                report_banner="banner.png",
                report_dir="reports"
            )

        assert "lookup_csv" in str(exc_info.value).lower()

    def test_invalid_lookup_csv_type_raises_error(self):
        """Non-list lookup_csv should raise ConfigValidationError."""
        with pytest.raises(ConfigValidationError) as exc_info:
            PersonalBestSettings(
                generate_report=True,
                lookup_csv="not a list",
                included_teams=["team1"],
                report_html="template.html",
                report_css="style.css",
                report_banner="banner.png",
                report_dir="reports"
            )

        assert "lookup_csv" in str(exc_info.value).lower()

    def test_empty_report_html_allowed(self):
        """Empty report_html is allowed (indicates using defaults)."""
        settings = PersonalBestSettings(
            generate_report=True,
            lookup_csv=["file.csv"],
            included_teams=["team1"],
            report_html="",
            report_css="style.css",
            report_banner="banner.png",
            report_dir="reports",
        )

        assert settings.report_html == ""

    def test_included_teams_can_be_empty(self):
        """included_teams can be empty list (optional filter)."""
        settings = PersonalBestSettings(
            generate_report=True,
            lookup_csv=["file.csv"],
            included_teams=[],
            report_html="template.html",
            report_css="style.css",
            report_banner="banner.png",
            report_dir="reports"
        )

        assert settings.included_teams == []


class TestTeamReportSettings:
    """Test TeamReportSettings dataclass."""

    def test_create_valid_team_report_settings(self):
        """Create TeamReportSettings with all required fields."""
        settings = TeamReportSettings(
            generate_report=True,
            lookup_csv=["file1.csv"],
            report_html="template.html",
            report_css="style.css",
            report_banner="banner.png",
            tour_history=["114測試賽1", "114測試賽2"],
            report_tour="114測試賽3",
            report_team=["測試學校A"],
            report_dir="reports/team_a"
        )

        assert settings.generate_report is True
        assert settings.lookup_csv == ["file1.csv"]
        assert settings.tour_history == ["114測試賽1", "114測試賽2"]
        assert settings.report_tour == "114測試賽3"
        assert settings.report_team == ["測試學校A"]

    def test_empty_report_team_raises_error(self):
        """Empty report_team list should raise ConfigValidationError."""
        with pytest.raises(ConfigValidationError) as exc_info:
            TeamReportSettings(
                generate_report=True,
                lookup_csv=["file.csv"],
                report_html="template.html",
                report_css="style.css",
                report_banner="",
                tour_history=["tour1"],
                report_tour="tour2",
                report_team=[],
                report_dir="reports"
            )

        assert "report_team" in str(exc_info.value).lower()

    def test_report_banner_can_be_empty(self):
        """report_banner can be empty string (no banner)."""
        settings = TeamReportSettings(
            generate_report=True,
            lookup_csv=["file.csv"],
            report_html="template.html",
            report_css="style.css",
            report_banner="",
            tour_history=["tour1"],
            report_tour="tour2",
            report_team=["team"],
            report_dir="reports"
        )

        assert settings.report_banner == ""

    def test_tour_history_can_be_empty(self):
        """tour_history can be empty list."""
        settings = TeamReportSettings(
            generate_report=False,
            lookup_csv=["file.csv"],
            report_html="template.html",
            report_css="style.css",
            report_banner="",
            tour_history=[],
            report_tour="tour",
            report_team=["team"],
            report_dir="reports"
        )

        assert settings.tour_history == []


class TestPersonalRecordsConfig:
    """Test PersonalRecordsConfig class."""

    def test_create_from_dict_valid(self):
        """Create PersonalRecordsConfig from valid dictionary."""
        data = {
            "cache": True,
            "cache_dir": "test_cache",
            "tournaments": {
                "114測試賽": {"date": "2025-01-15"}
            },
            "records": {
                "pb": {
                    "generate_report": True,
                    "lookup_csv": ["data.csv"],
                    "included_teams": ["team1"],
                    "report_html": "template.html",
                    "report_css": "style.css",
                    "report_banner": "banner.png",
                    "report_dir": "reports"
                }
            },
            "report": {
                "測試學校": {
                    "generate_report": True,
                    "lookup_csv": ["data.csv"],
                    "report_html": "template.html",
                    "report_css": "style.css",
                    "report_banner": "",
                    "tour_history": ["114測試賽"],
                    "report_tour": "114測試賽2",
                    "report_team": ["測試學校"],
                    "report_dir": "reports/team"
                }
            }
        }

        config = PersonalRecordsConfig.from_dict(data)

        assert config.cache is True
        assert config.cache_dir == "test_cache"
        assert "114測試賽" in config.tournaments
        assert "pb" in config.records
        assert "測試學校" in config.report

    def test_create_with_minimal_data(self):
        """Create PersonalRecordsConfig with minimal data."""
        data = {
            "tournaments": {},
            "records": {},
            "report": {}
        }

        config = PersonalRecordsConfig.from_dict(data)

        assert config.cache is False  # Default
        assert config.cache_dir == "cache"  # Default
        assert config.tournaments == {}
        assert config.records == {}
        assert config.report == {}

    def test_from_file_valid(self):
        """Load PersonalRecordsConfig from valid JSON file."""
        fixture_path = Path(__file__).parent / "fixtures" / "config" / "valid_personal_records_config.json"

        config = PersonalRecordsConfig.from_file(str(fixture_path))

        assert config.cache is True
        assert config.cache_dir == "test_cache"
        assert len(config.tournaments) == 2
        assert "pb" in config.records
        assert "測試學校A" in config.report

    def test_invalid_date_format_in_tournaments_raises_error(self):
        """Invalid tournament date format should raise error."""
        fixture_path = Path(__file__).parent / "fixtures" / "config" / "invalid_date_format.json"

        with pytest.raises(ConfigValidationError) as exc_info:
            PersonalRecordsConfig.from_file(str(fixture_path))

        assert "date" in str(exc_info.value).lower()

    def test_multiple_tournaments(self):
        """Handle multiple tournaments correctly."""
        data = {
            "tournaments": {
                "114測試賽1": {"date": "2025-01-15"},
                "114測試賽2": {"date": "2025-02-20"},
                "114測試賽3": {"date": "2025-03-10"}
            },
            "records": {},
            "report": {}
        }

        config = PersonalRecordsConfig.from_dict(data)

        assert len(config.tournaments) == 3
        assert config.tournaments["114測試賽1"].date == "2025-01-15"
        assert config.tournaments["114測試賽2"].date == "2025-02-20"

    def test_multiple_report_teams(self):
        """Handle multiple team reports correctly."""
        data = {
            "tournaments": {},
            "records": {},
            "report": {
                "team1": {
                    "generate_report": True,
                    "lookup_csv": ["data1.csv"],
                    "report_html": "template1.html",
                    "report_css": "style.css",
                    "report_banner": "banner1.png",
                    "tour_history": [],
                    "report_tour": "tour1",
                    "report_team": ["team1"],
                    "report_dir": "reports/team1"
                },
                "team2": {
                    "generate_report": False,
                    "lookup_csv": ["data2.csv"],
                    "report_html": "template2.html",
                    "report_css": "style.css",
                    "report_banner": "",
                    "tour_history": [],
                    "report_tour": "tour2",
                    "report_team": ["team2"],
                    "report_dir": "reports/team2"
                }
            }
        }

        config = PersonalRecordsConfig.from_dict(data)

        assert len(config.report) == 2
        assert config.report["team1"].generate_report is True
        assert config.report["team2"].generate_report is False

    def test_invalid_tournaments_type_raises_error(self):
        """Non-dict tournaments should raise ConfigSchemaError."""
        data = {
            "tournaments": "not a dict",
            "records": {},
            "report": {}
        }

        with pytest.raises(ConfigSchemaError) as exc_info:
            PersonalRecordsConfig.from_dict(data)

        assert "tournaments" in str(exc_info.value).lower()

    def test_invalid_records_type_raises_error(self):
        """Non-dict records should raise ConfigSchemaError."""
        data = {
            "tournaments": {},
            "records": "not a dict",
            "report": {}
        }

        with pytest.raises(ConfigSchemaError) as exc_info:
            PersonalRecordsConfig.from_dict(data)

        assert "records" in str(exc_info.value).lower()


class TestPersonalRecordsConfigIntegration:
    """Integration tests with real config files."""

    def test_load_actual_ctsa_personal_config(self):
        """Load the example personal records config.json."""
        config_path = Path(__file__).parent.parent / "examples" / "personal-records" / "config.json"

        config = PersonalRecordsConfig.from_file(str(config_path))

        # Verify structure
        assert len(config.tournaments) > 0
        assert "pb" in config.records
        assert len(config.report) > 0

        # Verify personal best settings
        pb_config = config.records["pb"]
        assert isinstance(pb_config.generate_report, bool)
        assert len(pb_config.lookup_csv) > 0
        assert len(pb_config.included_teams) > 0

        # Verify team reports
        for team_name, team_config in config.report.items():
            assert isinstance(team_config.generate_report, bool)
            assert len(team_config.lookup_csv) > 0
            assert len(team_config.report_team) > 0

    def test_all_tournament_dates_valid(self):
        """Verify all tournament dates in actual config are valid."""
        config_path = Path(__file__).parent.parent / "examples" / "personal-records" / "config.json"

        config = PersonalRecordsConfig.from_file(str(config_path))

        # All tournaments should have valid dates
        for tour_name, tour_info in config.tournaments.items():
            assert tour_info.date
            # Should be in YYYY-MM-DD format
            assert len(tour_info.date.split("-")) == 3


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
