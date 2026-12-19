# Configuration System

This module provides typed configuration classes for loading and validating config.json files used throughout the swimming competition data processing system.

## Overview

The config system supports two types of configurations:

1. **MergeConfig** - For CSV data consolidation scripts
2. **PersonalRecordsConfig** - For swimmer tracking and team reporting

All configuration classes provide:

- Type safety with dataclasses and type hints
- Automatic validation on load
- Clear error messages for misconfiguration
- Support for both absolute and relative file paths

Note: crawler modules (including KCSAT-family fetchers) do not change these config schemas.

## Installation

No external dependencies required - uses Python 3.9+ standard library only.

## Quick Start

### Loading Merge Configuration

```python
from octopus_cli.config import MergeConfig

# Load from default location (CWD/config.json)
config = MergeConfig.from_file()

# Access configuration values
csv_files = glob.glob(config.merge.glob_csv)
output_dir = config.merge.output_dir
columns = config.merge.columns
team_filter = config.merge.team_filter
```

### Loading Personal Records Configuration

```python
from octopus_cli.config import PersonalRecordsConfig

# Load from specific path
config = PersonalRecordsConfig.from_file("examples/personal-records/config.json")

# Access personal best settings
pb_config = config.records["pb"]
if pb_config.generate_report:
    for csv_file in pb_config.lookup_csv:
        # Process CSV files
        pass

# Iterate over team report configurations
for team_name, team_config in config.report.items():
    if team_config.generate_report:
        print(f"Generating report for {team_name}")
```

### Auto-Detection

```python
from octopus_cli.config import load_config

# Automatically detect config type and load
config = load_config("config.json")

# Check type
if isinstance(config, MergeConfig):
    print(f"Merge config: {config.merge.name}")
elif isinstance(config, PersonalRecordsConfig):
    print(f"Tournaments: {len(config.tournaments)}")
```

## Configuration Schemas

### MergeConfig Schema

Used by: `tpesa_merge_csv.py`, `merge_csv.py`

```json
{
    "cache": false,
    "cache_dir": "cache",
    "merge": {
        "name": "北市小",
        "glob_csv": "???北市小*.csv",
        "output_dir": "/path/to/output",
        "columns": ["名次", "歲級", "項目", "姓名", "單位名稱", "比賽成績", "備註", "賽事"],
        "tour_name_pattern": null,
        "team_filter": {
            "範例": ["範例國小", "範例實小"]
        }
    }
}
```

**Fields:**

- `cache` (bool): Enable/disable caching for data fetching
- `cache_dir` (str): Directory for cached files
- `merge.name` (str): Competition series identifier
- `merge.glob_csv` (str): Glob pattern to match CSV files for merging
- `merge.output_dir` (str): Output directory for merged CSV files
- `merge.columns` (list[str]): Standardized column order for output
- `merge.tour_name_pattern` (str|null): Optional regex to extract tournament name from filename
- `merge.team_filter` (dict): Team name mappings for filtering/consolidation

### PersonalRecordsConfig Schema

Used by: `personal_best.py`, `ctsa_personal_report.py`, `ctsa_team_report.py`

```json
{
    "cache": false,
    "cache_dir": "cache",
    "tournaments": {
        "105北市小南區": {"date": "2016-11-23"},
        "114總統盃": {"date": "2025-09-04"}
    },
    "records": {
        "pb": {
            "generate_report": true,
            "lookup_csv": ["/path/to/file1.csv", "/path/to/file2.csv"],
            "included_teams": ["範例國小", "範例203國中"],
            "report_html": "/path/to/template.html",
            "report_css": "/path/to/style.css",
            "report_banner": "/path/to/banner.png",
            "report_dir": "/path/to/reports"
        }
    },
    "report": {
        "範例國小": {
            "generate_report": true,
            "lookup_csv": ["/path/to/file1.csv"],
            "report_html": "/path/to/template.html",
            "report_css": "/path/to/style.css",
            "report_banner": "/path/to/banner.png",
            "tour_history": ["114全國北區B1", "114全小運"],
            "report_tour": "114全國北區B2",
            "report_team": ["範例國小", "範例國小Ａ"],
            "report_dir": "/path/to/team/reports"
        }
    }
}
```

**Fields:**

- `tournaments` (dict): Mapping of tournament names to TournamentInfo objects with dates
- `records.pb` (PersonalBestSettings): Personal best record generation settings
- `report.<team_name>` (TeamReportSettings): Team-specific report configurations

## Migration Guide

### Before: Manual JSON Loading

```python
import json

with open("config.json", "r", encoding="utf-8") as f:
    config = json.load(f).get("merge", None)

csv_files = glob.glob(config["glob_csv"])
output_dir = config.get("output_dir", ".")
team_filter = config.get("team_filter", False)
```

**Problems:**
- No type checking
- Manual error handling
- Inconsistent access patterns (dict access vs .get())
- No validation

### After: Typed Config Classes

```python
from octopus_cli.config import MergeConfig

config = MergeConfig.from_file()

csv_files = glob.glob(config.merge.glob_csv)
output_dir = config.merge.output_dir
team_filter = config.merge.team_filter
```

**Benefits:**
- IDE autocomplete for all fields
- Automatic validation on load
- Type safety
- Clear error messages
- Consistent access pattern

## API Reference

### MergeConfig

```python
class MergeConfig(BaseConfig):
    cache: bool = False
    cache_dir: str = "cache"
    merge: MergeSettings

    @classmethod
    def from_file(cls, path: str = "config.json") -> "MergeConfig":
        """Load from JSON file"""

    @classmethod
    def from_dict(cls, data: dict) -> "MergeConfig":
        """Load from dictionary"""
```

### MergeSettings

```python
class MergeSettings:
    name: str
    glob_csv: str
    output_dir: str
    columns: List[str]
    tour_name_pattern: Optional[str] = None
    team_filter: Dict[str, List[str]] = field(default_factory=dict)
```

### PersonalRecordsConfig

```python
class PersonalRecordsConfig(BaseConfig):
    cache: bool = False
    cache_dir: str = "cache"
    tournaments: Dict[str, TournamentInfo] = field(default_factory=dict)
    records: Dict[str, PersonalBestSettings] = field(default_factory=dict)
    report: Dict[str, TeamReportSettings] = field(default_factory=dict)

    @classmethod
    def from_file(cls, path: str = "config.json") -> "PersonalRecordsConfig":
        """Load from JSON file"""

    @classmethod
    def from_dict(cls, data: dict) -> "PersonalRecordsConfig":
        """Load from dictionary"""
```

### Utility Functions

```python
def load_config(path: str = "config.json") -> Union[MergeConfig, PersonalRecordsConfig]:
    """Auto-detect configuration type and load appropriate class"""

def detect_config_type(path: str = "config.json") -> str:
    """Detect config type without fully loading it. Returns 'merge' or 'personal_records'"""
```

## Error Handling

The config system provides clear, specific error messages:

```python
from octopus_cli.config import MergeConfig, ConfigNotFoundError, ConfigValidationError

try:
    config = MergeConfig.from_file("nonexistent.json")
except ConfigNotFoundError as e:
    print(f"Config file not found: {e.path}")
except ConfigValidationError as e:
    print(f"Validation error in field '{e.field}': {e}")
except ConfigSchemaError as e:
    print(f"Schema error: {e}")
```

**Exception Hierarchy:**
- `ConfigError` - Base exception for all config errors
  - `ConfigNotFoundError` - File doesn't exist
  - `ConfigSchemaError` - JSON structure doesn't match expected schema
  - `ConfigValidationError` - Validation failed (empty required field, wrong type, etc.)

## Validation Rules

### MergeConfig Validation

- `merge.name` - Must be non-empty string
- `merge.glob_csv` - Must be non-empty string
- `merge.output_dir` - Must be non-empty string
- `merge.columns` - Must be non-empty list
- `merge.team_filter` - Must be dict, values must be lists

### PersonalRecordsConfig Validation

- `tournaments.*.date` - Must be in YYYY-MM-DD format
- `records.pb.lookup_csv` - Must be non-empty list
- `records.pb.included_teams` - Must be list
- `report.*.lookup_csv` - Must be non-empty list
- `report.*.report_team` - Must be non-empty list

## Testing

Run the config tests with `uv run pytest test/test_config_*.py`.
The example files in `examples/` are loaded by these tests.

## Examples

### Example 1: Merge CSV Files

```python
from octopus_cli.config import MergeConfig
import glob
import pandas as pd

# Load configuration
config = MergeConfig.from_file()

# Find CSV files to merge
csv_files = glob.glob(config.merge.glob_csv)

# Process and merge
merged_dfs = []
for csv_file in csv_files:
    df = pd.read_csv(csv_file)
    merged_dfs.append(df)

merged_df = pd.concat(merged_dfs, ignore_index=True)
merged_df = merged_df[config.merge.columns]

# Save output
output_file = f"{config.merge.output_dir}/{config.merge.name}.csv"
merged_df.to_csv(output_file, index=False)

# Apply team filters
for filter_key, team_names in config.merge.team_filter.items():
    filtered_df = merged_df[merged_df["單位名稱"].isin(team_names)]
    output_file = f"{config.merge.output_dir}/{config.merge.name}-{filter_key}.csv"
    filtered_df.to_csv(output_file, index=False)
```

### Example 2: Generate Personal Best Reports

```python
from octopus_cli.config import PersonalRecordsConfig

# Load configuration
config = PersonalRecordsConfig.from_file()

# Get personal best settings
pb_config = config.records["pb"]

if pb_config.generate_report:
    # Load data from multiple CSV files
    all_data = []
    for csv_file in pb_config.lookup_csv:
        df = pd.read_csv(csv_file)
        # Filter to included teams
        df = df[df["單位名稱"].isin(pb_config.included_teams)]
        all_data.append(df)

    # Generate reports using templates
    # (implementation details omitted)
```

### Example 3: Generate Team Reports

```python
from octopus_cli.config import PersonalRecordsConfig

# Load configuration
config = PersonalRecordsConfig.from_file()

# Iterate over teams
for team_name, team_config in config.report.items():
    if not team_config.generate_report:
        print(f"Skipping {team_name} (disabled)")
        continue

    print(f"Generating report for {team_name}")

    # Load swimmer data
    for csv_file in team_config.lookup_csv:
        df = pd.read_csv(csv_file)
        # Filter to this team's name variations
        df = df[df["單位名稱"].isin(team_config.report_team)]

    # Generate report for current tournament
    print(f"  Tournament: {team_config.report_tour}")
    print(f"  History: {', '.join(team_config.tour_history)}")

    # Save to team-specific directory
    # output_path = team_config.report_dir
```

## Contributing

When adding new configuration types:

1. Create a new dataclass in `src/config/`
2. Inherit from `BaseConfig`
3. Implement `from_dict()` class method
4. Implement `__post_init__()` for validation
5. Add to `__init__.py` exports
6. Update this README with schema documentation
7. Add test cases

## Best Practices

1. **Use typed access:** Always use `config.merge.field_name` instead of dict-style access
2. **Let validation fail early:** Don't catch `ConfigValidationError` unless you have a good reason
3. **Use from_file() for production:** Use `from_dict()` only for testing
4. **Prefer relative paths:** Makes configs portable across machines
5. **Check generate_report flags:** Respect the enable/disable flags in config

## Troubleshooting

### "Configuration file not found"

Check that you're running the script from the correct directory, or provide an absolute/relative path to `from_file()`.

### "Validation error for field"

The config file is missing a required field or has an invalid value. Check the error message for the specific field name.

### "Schema error"

The JSON structure doesn't match the expected format. Ensure you're using the correct config type (MergeConfig vs PersonalRecordsConfig).

### "Unable to determine config type"

When using `load_config()`, the auto-detection failed. The config must contain either:
- A "merge" section for MergeConfig
- A "tournaments", "records", or "report" section for PersonalRecordsConfig

## Version History

- **1.0.0** (2025-12-05) - Initial release
  - MergeConfig support
  - PersonalRecordsConfig support
  - Auto-detection
  - Comprehensive validation
