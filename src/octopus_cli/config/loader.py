"""Auto-detection and loading utilities for configuration files."""

import json
from pathlib import Path
from typing import Union

from .merge_config import MergeConfig
from .records_config import PersonalRecordsConfig
from .exceptions import ConfigNotFoundError, ConfigSchemaError


def load_config(path: str = "config.json") -> Union[MergeConfig, PersonalRecordsConfig]:
    """Auto-detect configuration type and load the appropriate config class.

    This function examines the JSON structure to determine whether it's a
    MergeConfig or PersonalRecordsConfig, then loads it with the appropriate class.

    Detection logic:
    - If "merge" key exists → MergeConfig
    - If "tournaments" or "records" or "report" keys exist → PersonalRecordsConfig
    - Otherwise → Raise ConfigSchemaError

    Args:
        path: Path to the configuration file. Can be absolute or relative.
              Defaults to "config.json" in current working directory.

    Returns:
        Either a MergeConfig or PersonalRecordsConfig instance

    Raises:
        ConfigNotFoundError: If the config file doesn't exist
        ConfigSchemaError: If the config type cannot be determined or JSON is invalid
        ConfigValidationError: If validation fails

    Examples:
        >>> config = load_config()  # Load from CWD/config.json
        >>> config = load_config("examples/merge/config.json")
        >>> if isinstance(config, MergeConfig):
        ...     print(config.merge.glob_csv)
        >>> elif isinstance(config, PersonalRecordsConfig):
        ...     print(config.tournaments)
    """
    config_path = Path(path)

    if not config_path.exists():
        raise ConfigNotFoundError(str(config_path.absolute()))

    # Read and parse JSON
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise ConfigSchemaError(f"Invalid JSON in {path}: {e}")
    except Exception as e:
        raise ConfigSchemaError(f"Error reading {path}: {e}")

    if not isinstance(data, dict):
        raise ConfigSchemaError(f"Config file must contain a JSON object, got {type(data).__name__}")

    # Auto-detect config type
    if "merge" in data:
        return MergeConfig.from_dict(data)
    elif any(key in data for key in ["tournaments", "records", "report"]):
        return PersonalRecordsConfig.from_dict(data)
    else:
        raise ConfigSchemaError(
            f"Unable to determine config type. Config must contain either "
            f"'merge' (for MergeConfig) or 'tournaments'/'records'/'report' (for PersonalRecordsConfig)"
        )


def detect_config_type(path: str = "config.json") -> str:
    """Detect the type of configuration file without fully loading it.

    Args:
        path: Path to the configuration file

    Returns:
        Either "merge" or "personal_records"

    Raises:
        ConfigNotFoundError: If the config file doesn't exist
        ConfigSchemaError: If the config type cannot be determined
    """
    config_path = Path(path)

    if not config_path.exists():
        raise ConfigNotFoundError(str(config_path.absolute()))

    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise ConfigSchemaError(f"Invalid JSON in {path}: {e}")

    if not isinstance(data, dict):
        raise ConfigSchemaError(f"Config file must contain a JSON object")

    if "merge" in data:
        return "merge"
    elif any(key in data for key in ["tournaments", "records", "report"]):
        return "personal_records"
    else:
        raise ConfigSchemaError("Unable to determine config type")
