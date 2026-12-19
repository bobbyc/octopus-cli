# Configuration Package

Code: `src/octopus_cli/config/`. Used by the CSV merge and report scripts.

## 1. Public exports

`octopus_cli.config` exports:

- Base class: `BaseConfig`
- Merge classes: `MergeConfig`, `MergeSettings`
- Personal records classes: `PersonalRecordsConfig`, `TournamentInfo`, `PersonalBestSettings`, `TeamReportSettings`
- Loader functions: `load_config`, `detect_config_type`
- Exceptions: `ConfigError`, `ConfigNotFoundError`, `ConfigValidationError`, `ConfigSchemaError`

## 2. Exceptions

- **REQ-CFG-001**: `ConfigError` is the base class for all config exceptions.
- **REQ-CFG-002**: `ConfigNotFoundError(path)` stores `self.path` and raises when the config file does not exist.
- **REQ-CFG-003**: `ConfigSchemaError(message)` raises on invalid JSON, non-object JSON, or missing required top-level sections.
- **REQ-CFG-004**: `ConfigValidationError(message, field=None)` stores `self.field` and raises when field types, formats or non-empty rules fail.

## 3. Auto-detection and loading

Code: `config/loader.py`.

- **REQ-CFG-010**: `load_config(path="config.json")` checks that `path` exists; if not, it raises `ConfigNotFoundError`.
- **REQ-CFG-011**: `load_config` raises `ConfigSchemaError` when the file is invalid JSON or not a JSON object (`dict`).
- **REQ-CFG-012**: If `"merge"` is in the JSON object, `load_config` returns `MergeConfig.from_dict(data)`.
- **REQ-CFG-013**: Otherwise, if any of `"tournaments"`, `"records"` or `"report"` is in the object, `load_config` returns `PersonalRecordsConfig.from_dict(data)`.
- **REQ-CFG-014**: If none of those keys exist, `load_config` raises `ConfigSchemaError`.
- **REQ-CFG-015**: `detect_config_type(path="config.json")` returns `"merge"` or `"personal_records"` using the same key rules.

## 4. `BaseConfig` and `MergeConfig`

Code: `config/base.py`, `config/merge_config.py`.

- **REQ-CFG-020**: `BaseConfig` defines `cache: bool = False` and `cache_dir: str = "cache"`.
- **REQ-CFG-021**: `BaseConfig.from_file(path="config.json")` reads UTF-8 JSON and calls `cls.from_dict(data)`.
- **REQ-CFG-022**: `MergeConfig.from_dict(data)` raises `ConfigSchemaError` if `"merge"` is missing or is not a `dict`.
- **REQ-CFG-023**: `MergeSettings` requires non-empty `name`, `glob_csv`, `output_dir`, and non-empty list `columns`.
- **REQ-CFG-024**: `MergeSettings` validates that `team_filter` is a `dict` whose values are all `list` instances.
- **REQ-CFG-025**: `MergeConfig` validates that `merge` is not `None` and `cache_dir` is a `str`.

## 5. `PersonalRecordsConfig`

Code: `config/records_config.py`.

- **REQ-CFG-030**: `TournamentInfo` requires `date` to match `YYYY-MM-DD` (`\d{4}-\d{2}-\d{2}`) and represent a real calendar date.
- **REQ-CFG-031**: `PersonalBestSettings` requires `lookup_csv` to be a non-empty `list`, `included_teams` to be a `list`, and `report_html`, `report_css`, `report_banner`, `report_dir` to be `str` values (empty string allowed).
- **REQ-CFG-032**: `TeamReportSettings` requires `lookup_csv` and `report_team` to be non-empty `list` instances, `tour_history` to be a `list`, `report_tour` to be a non-empty `str`, and report path fields to be `str` values.
- **REQ-CFG-033**: `PersonalRecordsConfig` allows `tournaments`, `records` and `report` to be empty dictionaries when omitted.
- **REQ-CFG-034**: Example configs under `examples/merge/config.json` and `examples/personal-records/config.json` pass `load_config()`.
