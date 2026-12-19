"""Custom exceptions for configuration loading and validation."""


class ConfigError(Exception):
    """Base exception for all configuration-related errors."""
    pass


class ConfigNotFoundError(ConfigError):
    """Raised when a configuration file cannot be found."""

    def __init__(self, path: str):
        self.path = path
        super().__init__(f"Configuration file not found: {path}")


class ConfigValidationError(ConfigError):
    """Raised when configuration validation fails."""

    def __init__(self, message: str, field: str = None):
        self.field = field
        if field:
            super().__init__(f"Validation error for field '{field}': {message}")
        else:
            super().__init__(f"Validation error: {message}")


class ConfigSchemaError(ConfigError):
    """Raised when configuration JSON doesn't match expected schema."""

    def __init__(self, message: str):
        super().__init__(f"Schema error: {message}")
