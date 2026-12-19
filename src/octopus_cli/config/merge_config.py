"""Configuration classes for CSV merging operations."""

from dataclasses import dataclass, field
from typing import List, Dict, Optional

from .base import BaseConfig
from .exceptions import ConfigSchemaError, ConfigValidationError


@dataclass
class MergeSettings:
    """Settings for CSV merge operations.

    Attributes:
        name: Competition series identifier (e.g., "全小運", "總統盃", "北市小")
        glob_csv: Glob pattern to match CSV files for merging (e.g., "???全小運.csv")
        output_dir: Output directory for merged CSV files
        columns: Standardized column order for output CSV
        tour_name_pattern: Optional regex pattern to extract tournament name from filename
        team_filter: Dictionary mapping filter keys to team name lists for filtering
    """

    name: str
    glob_csv: str
    output_dir: str
    columns: List[str]
    tour_name_pattern: Optional[str] = None
    team_filter: Dict[str, List[str]] = field(default_factory=dict)

    def __post_init__(self):
        """Validate merge settings."""
        # Validate required string fields
        if not self.name:
            raise ConfigValidationError("Field 'name' cannot be empty", "merge.name")

        if not self.glob_csv:
            raise ConfigValidationError("Field 'glob_csv' cannot be empty", "merge.glob_csv")

        if not self.output_dir:
            raise ConfigValidationError("Field 'output_dir' cannot be empty", "merge.output_dir")

        # Validate columns list
        if not self.columns:
            raise ConfigValidationError("Field 'columns' must contain at least one column", "merge.columns")

        if not isinstance(self.columns, list):
            raise ConfigValidationError(
                f"Field 'columns' must be a list, got {type(self.columns).__name__}",
                "merge.columns"
            )

        # Validate team_filter structure
        if not isinstance(self.team_filter, dict):
            raise ConfigValidationError(
                f"Field 'team_filter' must be a dict, got {type(self.team_filter).__name__}",
                "merge.team_filter"
            )

        for key, value in self.team_filter.items():
            if not isinstance(value, list):
                raise ConfigValidationError(
                    f"Team filter value for '{key}' must be a list, got {type(value).__name__}",
                    f"merge.team_filter.{key}"
                )


@dataclass
class MergeConfig(BaseConfig):
    """Configuration for CSV merging scripts.

    Used by: tp_merge_csv.py, tpesa_merge_csv.py, merge_csv.py, ctsa_merge_*.py

    Attributes:
        cache: Whether to enable caching for data fetching
        cache_dir: Directory for cached files
        merge: Merge-specific settings
    """

    merge: MergeSettings = None

    @classmethod
    def from_dict(cls, data: dict) -> "MergeConfig":
        """Load MergeConfig from a dictionary.

        Args:
            data: Dictionary containing configuration data

        Returns:
            MergeConfig instance

        Raises:
            ConfigSchemaError: If 'merge' section is missing or invalid
            ConfigValidationError: If validation fails
        """
        # Extract base config fields
        cache = data.get("cache", False)
        cache_dir = data.get("cache_dir", "cache")

        # Extract and validate merge section
        merge_data = data.get("merge")
        if merge_data is None:
            raise ConfigSchemaError("Missing required 'merge' section in config")

        if not isinstance(merge_data, dict):
            raise ConfigSchemaError(
                f"'merge' section must be a dictionary, got {type(merge_data).__name__}"
            )

        # Create MergeSettings from dict
        try:
            merge_settings = MergeSettings(
                name=merge_data.get("name", ""),
                glob_csv=merge_data.get("glob_csv", ""),
                output_dir=merge_data.get("output_dir", ""),
                columns=merge_data.get("columns", []),
                tour_name_pattern=merge_data.get("tour_name_pattern"),
                team_filter=merge_data.get("team_filter", {})
            )
        except TypeError as e:
            raise ConfigSchemaError(f"Error creating MergeSettings: {e}")

        return cls(
            cache=cache,
            cache_dir=cache_dir,
            merge=merge_settings
        )

    def __post_init__(self):
        """Validate the configuration."""
        if self.merge is None:
            raise ConfigValidationError("'merge' settings cannot be None")

        # Validate cache_dir
        if not isinstance(self.cache_dir, str):
            raise ConfigValidationError(
                f"'cache_dir' must be a string, got {type(self.cache_dir).__name__}",
                "cache_dir"
            )
