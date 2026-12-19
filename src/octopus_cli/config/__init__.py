"""Configuration management for swimming competition data processing.

This module provides typed configuration classes for loading and validating
config.json files used throughout the project.

Supported configuration types:
- MergeConfig: For CSV data consolidation scripts
- PersonalRecordsConfig: For swimmer tracking and team reporting

Basic usage:
    >>> from octopus_cli.config import MergeConfig
    >>> config = MergeConfig.from_file()
    >>> csv_files = glob.glob(config.merge.glob_csv)

    >>> from octopus_cli.config import PersonalRecordsConfig
    >>> config = PersonalRecordsConfig.from_file()
    >>> pb_settings = config.records["pb"]

Auto-detection:
    >>> from octopus_cli.config import load_config
    >>> config = load_config()  # Auto-detects type
"""

from .base import BaseConfig
from .exceptions import (
    ConfigError,
    ConfigNotFoundError,
    ConfigValidationError,
    ConfigSchemaError
)
from .merge_config import MergeConfig, MergeSettings
from .records_config import (
    PersonalRecordsConfig,
    TournamentInfo,
    PersonalBestSettings,
    TeamReportSettings
)
from .loader import load_config, detect_config_type

__all__ = [
    # Base classes
    "BaseConfig",

    # Exceptions
    "ConfigError",
    "ConfigNotFoundError",
    "ConfigValidationError",
    "ConfigSchemaError",

    # Merge configuration
    "MergeConfig",
    "MergeSettings",

    # Personal records configuration
    "PersonalRecordsConfig",
    "TournamentInfo",
    "PersonalBestSettings",
    "TeamReportSettings",

    # Utilities
    "load_config",
    "detect_config_type",
]

__version__ = "1.0.0"
