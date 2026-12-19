"""Test cases for config exception classes."""

import pytest
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from octopus_cli.config.exceptions import (
    ConfigError,
    ConfigNotFoundError,
    ConfigValidationError,
    ConfigSchemaError
)


class TestConfigError:
    """Test base ConfigError exception."""

    def test_config_error_is_exception(self):
        """ConfigError should inherit from Exception."""
        assert issubclass(ConfigError, Exception)

    def test_config_error_message(self):
        """ConfigError should store message."""
        error = ConfigError("Test error message")
        assert str(error) == "Test error message"


class TestConfigNotFoundError:
    """Test ConfigNotFoundError exception."""

    def test_inherits_from_config_error(self):
        """ConfigNotFoundError should inherit from ConfigError."""
        assert issubclass(ConfigNotFoundError, ConfigError)

    def test_stores_path(self):
        """ConfigNotFoundError should store the file path."""
        path = "/path/to/config.json"
        error = ConfigNotFoundError(path)
        assert error.path == path

    def test_error_message_includes_path(self):
        """Error message should include the file path."""
        path = "/path/to/config.json"
        error = ConfigNotFoundError(path)
        assert path in str(error)
        assert "not found" in str(error).lower()

    def test_can_be_raised_and_caught(self):
        """ConfigNotFoundError can be raised and caught."""
        with pytest.raises(ConfigNotFoundError) as exc_info:
            raise ConfigNotFoundError("/missing/file.json")

        assert exc_info.value.path == "/missing/file.json"


class TestConfigValidationError:
    """Test ConfigValidationError exception."""

    def test_inherits_from_config_error(self):
        """ConfigValidationError should inherit from ConfigError."""
        assert issubclass(ConfigValidationError, ConfigError)

    def test_message_without_field(self):
        """ConfigValidationError can be created without field name."""
        error = ConfigValidationError("Something is wrong")
        assert error.field is None
        assert "Validation error" in str(error)
        assert "Something is wrong" in str(error)

    def test_message_with_field(self):
        """ConfigValidationError can include field name."""
        error = ConfigValidationError("Must be non-empty", field="merge.name")
        assert error.field == "merge.name"
        assert "merge.name" in str(error)
        assert "Must be non-empty" in str(error)

    def test_field_attribute_stored(self):
        """Field name should be stored in field attribute."""
        error = ConfigValidationError("Error", field="test_field")
        assert error.field == "test_field"

    def test_can_be_raised_and_caught(self):
        """ConfigValidationError can be raised and caught."""
        with pytest.raises(ConfigValidationError) as exc_info:
            raise ConfigValidationError("Invalid value", field="test.field")

        assert exc_info.value.field == "test.field"
        assert "Invalid value" in str(exc_info.value)


class TestConfigSchemaError:
    """Test ConfigSchemaError exception."""

    def test_inherits_from_config_error(self):
        """ConfigSchemaError should inherit from ConfigError."""
        assert issubclass(ConfigSchemaError, ConfigError)

    def test_error_message(self):
        """ConfigSchemaError should format message correctly."""
        error = ConfigSchemaError("Missing required field")
        assert "Schema error" in str(error)
        assert "Missing required field" in str(error)

    def test_can_be_raised_and_caught(self):
        """ConfigSchemaError can be raised and caught."""
        with pytest.raises(ConfigSchemaError) as exc_info:
            raise ConfigSchemaError("Invalid schema structure")

        assert "Invalid schema structure" in str(exc_info.value)


class TestExceptionHierarchy:
    """Test exception hierarchy and inheritance."""

    def test_all_inherit_from_config_error(self):
        """All config exceptions should inherit from ConfigError."""
        exceptions = [
            ConfigNotFoundError("/path"),
            ConfigValidationError("msg"),
            ConfigSchemaError("msg")
        ]

        for exc in exceptions:
            assert isinstance(exc, ConfigError)

    def test_all_inherit_from_exception(self):
        """All config exceptions should inherit from base Exception."""
        exceptions = [
            ConfigError("msg"),
            ConfigNotFoundError("/path"),
            ConfigValidationError("msg"),
            ConfigSchemaError("msg")
        ]

        for exc in exceptions:
            assert isinstance(exc, Exception)

    def test_can_catch_with_base_class(self):
        """Config exceptions can be caught using ConfigError base class."""
        with pytest.raises(ConfigError):
            raise ConfigNotFoundError("/path")

        with pytest.raises(ConfigError):
            raise ConfigValidationError("msg")

        with pytest.raises(ConfigError):
            raise ConfigSchemaError("msg")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
