"""Base configuration class with common loading and validation logic."""

import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar, Type

from .exceptions import ConfigNotFoundError, ConfigSchemaError


T = TypeVar('T', bound='BaseConfig')


@dataclass
class BaseConfig(ABC):
    """Abstract base class for all configuration types.

    Attributes:
        cache: Whether to enable caching for data fetching
        cache_dir: Directory for cached files
    """

    cache: bool = False
    cache_dir: str = "cache"

    @classmethod
    def from_file(cls: Type[T], path: str = "config.json") -> T:
        """Load configuration from a JSON file.

        Args:
            path: Path to the configuration file. Can be absolute or relative.
                  Defaults to "config.json" in current working directory.

        Returns:
            An instance of the configuration class.

        Raises:
            ConfigNotFoundError: If the config file doesn't exist.
            ConfigSchemaError: If the JSON cannot be parsed or doesn't match schema.
            ConfigValidationError: If validation fails in __post_init__.
        """
        config_path = Path(path)

        if not config_path.exists():
            raise ConfigNotFoundError(str(config_path.absolute()))

        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            raise ConfigSchemaError(f"Invalid JSON in {path}: {e}")
        except Exception as e:
            raise ConfigSchemaError(f"Error reading {path}: {e}")

        return cls.from_dict(data)

    @classmethod
    @abstractmethod
    def from_dict(cls: Type[T], data: dict) -> T:
        """Load configuration from a dictionary.

        This method must be implemented by subclasses to handle their specific
        schema structure and nested dataclasses.

        Args:
            data: Dictionary containing configuration data (typically from JSON).

        Returns:
            An instance of the configuration class.

        Raises:
            ConfigSchemaError: If required fields are missing or types don't match.
            ConfigValidationError: If validation fails in __post_init__.
        """
        pass

    @abstractmethod
    def __post_init__(self):
        """Validate configuration after initialization.

        This method is called automatically after dataclass __init__.
        Subclasses should implement this to validate their specific fields.

        Raises:
            ConfigValidationError: If validation fails.
        """
        pass

    def _validate_required_field(self, field_name: str, field_value, field_type: type = None):
        """Helper method to validate that a required field is present and not empty.

        Args:
            field_name: Name of the field being validated
            field_value: Value of the field
            field_type: Expected type of the field (optional)

        Raises:
            ConfigValidationError: If the field is None, empty, or wrong type
        """
        from .exceptions import ConfigValidationError

        if field_value is None:
            raise ConfigValidationError(f"Field '{field_name}' is required but is None", field_name)

        # Check for empty strings, lists, or dicts
        if isinstance(field_value, (str, list, dict)) and not field_value:
            raise ConfigValidationError(f"Field '{field_name}' cannot be empty", field_name)

        # Optionally check type
        if field_type and not isinstance(field_value, field_type):
            raise ConfigValidationError(
                f"Field '{field_name}' must be of type {field_type.__name__}, got {type(field_value).__name__}",
                field_name
            )
