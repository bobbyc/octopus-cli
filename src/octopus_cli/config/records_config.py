"""Configuration classes for personal records and team reporting."""

from dataclasses import dataclass, field
from datetime import datetime
import re
from typing import List, Dict

from .base import BaseConfig
from .exceptions import ConfigSchemaError, ConfigValidationError


@dataclass
class TournamentInfo:
    """Information about a single tournament.

    Attributes:
        date: Tournament date in YYYY-MM-DD format
    """

    date: str

    def __post_init__(self):
        """Validate tournament info."""
        if not self.date:
            raise ConfigValidationError("Tournament date cannot be empty", "tournaments.*.date")

        # Validate date format strictly (YYYY-MM-DD with leading zeros)
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", self.date):
            raise ConfigValidationError(
                f"Invalid date format '{self.date}'. Expected YYYY-MM-DD",
                "tournaments.*.date",
            )

        # Validate that the date is a real calendar day
        try:
            datetime.strptime(self.date, "%Y-%m-%d")
        except ValueError:
            raise ConfigValidationError(
                f"Invalid date value '{self.date}'. Expected a real YYYY-MM-DD date",
                "tournaments.*.date",
            )


@dataclass
class PersonalBestSettings:
    """Settings for personal best record generation.

    Attributes:
        generate_report: Whether to generate personal best reports
        lookup_csv: List of CSV file paths to search for records
        included_teams: List of team names to include in reports
        report_html: Path to HTML template file
        report_css: Path to CSS stylesheet file
        report_banner: Path to banner image file
        report_dir: Output directory for generated reports
    """

    generate_report: bool
    lookup_csv: List[str]
    included_teams: List[str]
    report_html: str
    report_css: str
    report_banner: str
    report_dir: str

    def __post_init__(self):
        """Validate personal best settings."""
        # Validate lookup_csv
        if not isinstance(self.lookup_csv, list):
            raise ConfigValidationError(
                f"'lookup_csv' must be a list, got {type(self.lookup_csv).__name__}",
                "records.pb.lookup_csv"
            )

        if not self.lookup_csv:
            raise ConfigValidationError(
                "'lookup_csv' must contain at least one CSV file",
                "records.pb.lookup_csv"
            )

        # Validate included_teams
        if not isinstance(self.included_teams, list):
            raise ConfigValidationError(
                f"'included_teams' must be a list, got {type(self.included_teams).__name__}",
                "records.pb.included_teams"
            )

        # report_html/report_css/report_dir may be empty to indicate defaults.
        # Only validate types (dataclass fields are expected to be strings).
        for field_name, field_value in (
            ("report_html", self.report_html),
            ("report_css", self.report_css),
            ("report_banner", self.report_banner),
            ("report_dir", self.report_dir),
        ):
            if not isinstance(field_value, str):
                raise ConfigValidationError(
                    f"'{field_name}' must be a string, got {type(field_value).__name__}",
                    f"records.pb.{field_name}",
                )


@dataclass
class TeamReportSettings:
    """Settings for team-specific report generation.

    Attributes:
        generate_report: Whether to generate reports for this team
        lookup_csv: List of CSV file paths to search for swimmer data
        report_html: Path to HTML template file
        report_css: Path to CSS stylesheet file
        report_banner: Path to banner image file (can be empty)
        tour_history: List of recent tournament names to display
        report_tour: Current tournament being reported
        report_team: List of team name variations
        report_dir: Output directory for team reports
    """

    generate_report: bool
    lookup_csv: List[str]
    report_html: str
    report_css: str
    report_banner: str
    tour_history: List[str]
    report_tour: str
    report_team: List[str]
    report_dir: str

    def __post_init__(self):
        """Validate team report settings."""
        # Validate lookup_csv
        if not isinstance(self.lookup_csv, list):
            raise ConfigValidationError(
                f"'lookup_csv' must be a list, got {type(self.lookup_csv).__name__}",
                "report.*.lookup_csv"
            )

        if not self.lookup_csv:
            raise ConfigValidationError(
                "'lookup_csv' must contain at least one CSV file",
                "report.*.lookup_csv"
            )

        # Validate tour_history
        if not isinstance(self.tour_history, list):
            raise ConfigValidationError(
                f"'tour_history' must be a list, got {type(self.tour_history).__name__}",
                "report.*.tour_history"
            )

        # Validate report_team
        if not isinstance(self.report_team, list):
            raise ConfigValidationError(
                f"'report_team' must be a list, got {type(self.report_team).__name__}",
                "report.*.report_team"
            )

        if not self.report_team:
            raise ConfigValidationError(
                "'report_team' must contain at least one team name",
                "report.*.report_team"
            )

        # report_html/report_css/report_banner/report_dir may be empty to indicate defaults.
        for field_name, field_value in (
            ("report_html", self.report_html),
            ("report_css", self.report_css),
            ("report_banner", self.report_banner),
            ("report_dir", self.report_dir),
        ):
            if not isinstance(field_value, str):
                raise ConfigValidationError(
                    f"'{field_name}' must be a string, got {type(field_value).__name__}",
                    f"report.*.{field_name}",
                )

        if not self.report_tour:
            raise ConfigValidationError("'report_tour' cannot be empty", "report.*.report_tour")


@dataclass
class PersonalRecordsConfig(BaseConfig):
    """Configuration for personal records and team reporting scripts.

    Used by: personal_best.py, ctsa_personal_report.py, ctsa_team_report.py

    Attributes:
        cache: Whether to enable caching for data fetching
        cache_dir: Directory for cached files
        tournaments: Dictionary of tournament names to TournamentInfo
        records: Dictionary containing personal best settings (key: "pb")
        report: Dictionary of team names to TeamReportSettings
    """

    tournaments: Dict[str, TournamentInfo] = field(default_factory=dict)
    records: Dict[str, PersonalBestSettings] = field(default_factory=dict)
    report: Dict[str, TeamReportSettings] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict) -> "PersonalRecordsConfig":
        """Load PersonalRecordsConfig from a dictionary.

        Args:
            data: Dictionary containing configuration data

        Returns:
            PersonalRecordsConfig instance

        Raises:
            ConfigSchemaError: If required sections are missing or invalid
            ConfigValidationError: If validation fails
        """
        # Extract base config fields
        cache = data.get("cache", False)
        cache_dir = data.get("cache_dir", "cache")

        # Parse tournaments
        tournaments = {}
        tournaments_data = data.get("tournaments", {})
        if not isinstance(tournaments_data, dict):
            raise ConfigSchemaError(
                f"'tournaments' section must be a dictionary, got {type(tournaments_data).__name__}"
            )

        for name, info in tournaments_data.items():
            if not isinstance(info, dict):
                raise ConfigSchemaError(
                    f"Tournament '{name}' must be a dictionary, got {type(info).__name__}"
                )
            try:
                tournaments[name] = TournamentInfo(date=info.get("date", ""))
            except ConfigValidationError:
                raise
            except Exception as e:
                raise ConfigSchemaError(f"Error parsing tournament '{name}': {e}")

        # Parse records section
        records = {}
        records_data = data.get("records", {})
        if not isinstance(records_data, dict):
            raise ConfigSchemaError(
                f"'records' section must be a dictionary, got {type(records_data).__name__}"
            )

        for key, settings_data in records_data.items():
            if not isinstance(settings_data, dict):
                raise ConfigSchemaError(
                    f"Records entry '{key}' must be a dictionary, got {type(settings_data).__name__}"
                )
            try:
                records[key] = PersonalBestSettings(
                    generate_report=settings_data.get("generate_report", False),
                    lookup_csv=settings_data.get("lookup_csv", []),
                    included_teams=settings_data.get("included_teams", []),
                    report_html=settings_data.get("report_html", ""),
                    report_css=settings_data.get("report_css", ""),
                    report_banner=settings_data.get("report_banner", ""),
                    report_dir=settings_data.get("report_dir", "")
                )
            except ConfigValidationError:
                raise
            except Exception as e:
                raise ConfigSchemaError(f"Error parsing records.{key}: {e}")

        # Parse report section
        report = {}
        report_data = data.get("report", {})
        if not isinstance(report_data, dict):
            raise ConfigSchemaError(
                f"'report' section must be a dictionary, got {type(report_data).__name__}"
            )

        for team_name, team_data in report_data.items():
            if not isinstance(team_data, dict):
                raise ConfigSchemaError(
                    f"Report entry '{team_name}' must be a dictionary, got {type(team_data).__name__}"
                )
            try:
                report[team_name] = TeamReportSettings(
                    generate_report=team_data.get("generate_report", False),
                    lookup_csv=team_data.get("lookup_csv", []),
                    report_html=team_data.get("report_html", ""),
                    report_css=team_data.get("report_css", ""),
                    report_banner=team_data.get("report_banner", ""),
                    tour_history=team_data.get("tour_history", []),
                    report_tour=team_data.get("report_tour", ""),
                    report_team=team_data.get("report_team", []),
                    report_dir=team_data.get("report_dir", "")
                )
            except ConfigValidationError:
                raise
            except Exception as e:
                raise ConfigSchemaError(f"Error parsing report.{team_name}: {e}")

        return cls(
            cache=cache,
            cache_dir=cache_dir,
            tournaments=tournaments,
            records=records,
            report=report
        )

    def __post_init__(self):
        """Validate the configuration."""
        # Validate cache_dir
        if not isinstance(self.cache_dir, str):
            raise ConfigValidationError(
                f"'cache_dir' must be a string, got {type(self.cache_dir).__name__}",
                "cache_dir"
            )

        # Note: tournaments, records, and report can be empty dicts
        # Individual scripts will check for their required sections
