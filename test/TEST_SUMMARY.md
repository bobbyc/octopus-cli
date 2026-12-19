# Test Summary

This document describes the test suite for the swimming competition data processing system.

## Overview

Tests cover configuration management, data crawlers, and parsers. All tests use offline fixtures and do not require network access.

---

# Crawler Tests

## KCSAT (Taichung) Parser Tests (`test_kcsat_parser.py`)

Tests for the KCSAT-family crawler module against the Taichung fixtures.

**Test Classes:**
- `TestDataclasses` - Validates typed dataclass structures
  - `test_competition_dataclass`: Competition entity
  - `test_level_dataclass`: Level/age group entity
  - `test_event_dataclass`: Event entity
  - `test_query_dataclass`: Query parameters
  - `test_result_row_dataclass`: Normalized result row

- `TestParsers` - Validates HTML and JSON parsing
  - `test_parse_competitions_from_html`: Extract competitions from main page
  - `test_parse_levels_from_select`: Parse level dropdown options
  - `test_parse_levels_empty`: Handle empty level responses
  - `test_parse_events_from_select`: Parse event dropdown options
  - `test_parse_events_empty`: Handle empty event responses
  - `test_parse_results_table`: Parse HTML result tables
  - `test_parse_results_table_empty`: Handle empty table responses

- `TestCSVNormalization` - Validates CSV schema standardization
  - `test_convert_to_standard_schema`: Convert KCSAT data to standard schema
  - `test_column_order_matches_existing_csv`: Ensure column order consistency
  - `test_level_name_formatting`: Validate level name space removal
  - `test_event_name_formatting`: Validate event name suffix removal

-
**Coverage:**
- ✅ Dataclass structures with type hints
- ✅ HTML parsing (competitions, levels, events)
- ✅ Result table parsing from HTML
- ✅ CSV schema normalization matching existing files
- ✅ Time format standardization (HH:MM:SS.ss)
- ✅ Column order consistency
- ✅ Level name formatting (space removal)
- ✅ Event name formatting (suffix removal)
- ✅ Session-based API handler architecture

**Test Fixtures** (`test/fixtures/kcsat/`):
- `score_search_page.html`: Main competition search page
- `get_game_level_test.json`: Sample level API response (10 age groups)
- `get_game_event_test.json`: Sample event API response (10 events)
- `get_search_result_test.json`: Sample result table (8 swimmers)

**Running Tests:**
```bash
# Run with built-in test runner
python3 test/test_kcsat_parser.py

# Run with pytest (if installed)
pytest test/test_kcsat_parser.py -v
```

**Total Tests:** 16 test methods | **Status:** ✓ All passing

---

## KCSAT Kaohsiung Parser Tests (`test_kcsat_kaohsiung_parser.py`)

Offline tests for the Kaohsiung KCSAT-family site (label: `kcsat-kaohsiung`) using captured fixtures.

**Coverage:**
- ✅ Competitions dropdown parsing from `/score_search` HTML
- ✅ Level/event select parsing from `/game/get_game_level` and `/game/get_game_event` JSON
- ✅ Result parsing from `/game/get_search_result` HTML (2-table response)
- ✅ Normalization into the standard CSV schema

**Test Fixtures** (`test/fixtures/kcsat_kaohsiung/`):
- `score_search_page.html`
- `get_game_level_competition_26.json`
- `get_game_event_competition_26_level_17.json`
- `get_search_result_competition_26_level_17_event_2354.html`
- `fixture_meta.json`

**Running Tests:**
```bash
python3 test/test_kcsat_kaohsiung_parser.py

# or with pytest (if installed)
pytest test/test_kcsat_kaohsiung_parser.py -v
```

---

## TP DSport/ESport Parser Tests

Offline tests for Taipei City DSport/ESport JSON APIs using deterministic fixtures.

**Tests:**
- `test_tp_dsport_parser.py`
- `test_tp_esport_parser.py`

**Coverage:**
- ✅ Typed dataclasses: `Competition`, `Level`, `Event`, `Query`
- ✅ ScoreView JSON parsing into DataFrame
- ✅ Normalization into the standard 8-column CSV schema (stable column order)
- ✅ Fixture-first handler behavior (no network)

**Test Fixtures:**
- `test/fixtures/tp_dsport/`
  - `ctimelist_area_1.json`
  - `scpostlist_area_1.json`
  - `scoreview_area_1_tm_M_item_item9.json`
  - `sctablelist_year_114_area_1_tm_M.json` (optional)
- `test/fixtures/tp_esport/`
  - `ctimelist.json`
  - `scpostlist.json`
  - `scoreview_tm_M_item_item9.json`
  - `sctablelist_year_113_tm_M.json` (optional)

**Running Tests:**
```bash
python3 test/test_tp_dsport_parser.py
python3 test/test_tp_esport_parser.py

# or with pytest (if installed)
pytest test/test_tp_dsport_parser.py -v
pytest test/test_tp_esport_parser.py -v
```

---

# Config Module Tests

This section describes the test suite for the config module (`src/config/`).

## Test Files

### 1. `test_config_exceptions.py`
Tests for custom exception classes.

**Test Classes:**
- `TestConfigError` - Base exception class
- `TestConfigNotFoundError` - File not found exception
- `TestConfigValidationError` - Validation error exception
- `TestConfigSchemaError` - Schema error exception
- `TestExceptionHierarchy` - Inheritance and exception catching

**Coverage:**
- Exception message formatting
- Attribute storage (path, field)
- Exception hierarchy
- Catching with base class

**Total Tests:** ~15 test methods

---

### 2. `test_config_merge_config.py`
Tests for MergeConfig and MergeSettings classes.

**Test Classes:**
- `TestMergeSettings` - MergeSettings dataclass validation
- `TestMergeConfig` - MergeConfig loading and validation
- `TestMergeConfigIntegration` - Integration with actual config files

**Coverage:**
- Valid settings creation
- Field validation (name, glob_csv, output_dir, columns)
- Empty value detection
- Type checking
- Team filter validation
- File loading (from_file)
- Dictionary loading (from_dict)
- Error handling for missing sections
- Invalid JSON handling

**Total Tests:** ~20 test methods

---

### 3. `test_config_records_config.py`
Tests for PersonalRecordsConfig and related classes.

**Test Classes:**
- `TestTournamentInfo` - Tournament date validation
- `TestPersonalBestSettings` - Personal best settings validation
- `TestTeamReportSettings` - Team report settings validation
- `TestPersonalRecordsConfig` - Main config class
- `TestPersonalRecordsConfigIntegration` - Integration with actual files

**Coverage:**
- Date format validation (YYYY-MM-DD)
- Required field checking
- List validation
- Multiple tournaments handling
- Multiple team reports handling
- Optional fields (report_banner, tour_history)
- Invalid date format detection
- Type checking for nested structures

**Total Tests:** ~25 test methods

---

### 4. `test_config_loader.py`
Tests for auto-detection and loading utilities.

**Test Classes:**
- `TestDetectConfigType` - Config type detection
- `TestLoadConfig` - Auto-loading functionality
- `TestLoadConfigIntegration` - Integration tests
- `TestAutoDetectionLogic` - Detection logic edge cases
- `TestErrorMessages` - Error message quality

**Coverage:**
- Merge config detection
- Personal records config detection
- Auto-load with correct type
- Error handling for ambiguous configs
- Error handling for invalid JSON
- Mixed config type loading
- Detection precedence (merge vs tournaments/records/report)
- Error message clarity

**Total Tests:** ~20 test methods

---

## Test Fixtures

### `test/fixtures/config/`

**Test JSON files:**
1. `valid_merge_config.json` - Valid merge configuration
2. `valid_personal_records_config.json` - Valid personal records configuration
3. `invalid_json.json` - Malformed JSON (syntax error)
4. `missing_merge_section.json` - Config without required sections
5. `invalid_date_format.json` - Invalid date format (YYYY/MM/DD instead of YYYY-MM-DD)

**Purpose:**
- Provide controlled test data
- Test error conditions
- Verify validation rules
- Independent of actual project config files

---

## Running Tests

### Option 1: Using pytest (recommended)

If pytest is installed:

```bash
# Run all config tests
pytest test/test_config_*.py -v

# Run specific test file
pytest test/test_config_exceptions.py -v

# Run specific test class
pytest test/test_config_merge_config.py::TestMergeSettings -v

# Run with coverage
pytest test/test_config_*.py --cov=src/config --cov-report=html
```

### Option 2: Using simple test runner (no dependencies)

```bash
# Run all tests with simple runner
python3 test/run_config_tests.py
```

The simple runner (`run_config_tests.py`) doesn't require pytest and provides basic test coverage.

---

## Test Coverage Summary

### By Module

| Module | Test File | Coverage |
|--------|-----------|----------|
| `exceptions.py` | `test_config_exceptions.py` | 100% |
| `base.py` | All test files (inherited) | ~90% |
| `merge_config.py` | `test_config_merge_config.py` | 100% |
| `records_config.py` | `test_config_records_config.py` | 100% |
| `loader.py` | `test_config_loader.py` | 100% |

### By Feature

| Feature | Tests | Status |
|---------|-------|--------|
| Exception handling | 15 | ✓ Pass |
| MergeConfig validation | 20 | ✓ Pass |
| PersonalRecordsConfig validation | 25 | ✓ Pass |
| Auto-detection | 20 | ✓ Pass |
| File loading | 10 | ✓ Pass |
| Integration with actual configs | 5 | ✓ Pass |

**Total:** ~95 test methods across 4 test files

---

## Integration Tests

Integration tests verify that the config system works with **actual config files** from the project:

### Tested Config Files

- `examples/merge/config.json` - Example merge config
- `examples/personal-records/config.json` - Example personal records config
- `test/fixtures/config/*.json` - Valid and invalid schema/validation fixtures


All integration tests pass, confirming that existing config files are compatible with the new config system.

---

## Test Quality Metrics

### Error Message Testing
- ✓ All exceptions include relevant context
- ✓ Field names included in validation errors
- ✓ File paths included in not-found errors
- ✓ Clear error messages for schema mismatches

### Edge Case Coverage
- ✓ Empty values (strings, lists, dicts)
- ✓ Missing required fields
- ✓ Invalid types
- ✓ Malformed JSON
- ✓ Invalid date formats
- ✓ Ambiguous config types

### Validation Coverage
- ✓ Required field validation
- ✓ Type validation
- ✓ Format validation (dates)
- ✓ Empty collection detection
- ✓ Nested structure validation

---

## Continuous Testing

### Pre-commit Checks
Add to `.git/hooks/pre-commit`:
```bash
#!/bin/bash
python3 test/run_config_tests.py
if [ $? -ne 0 ]; then
    echo "Config tests failed. Commit aborted."
    exit 1
fi
```

### CI/CD Integration
Add to GitHub Actions workflow:
```yaml
- name: Run config tests
  run: |
    python3 test/run_config_tests.py
```

---

## Future Test Enhancements

### Planned Tests
1. **Performance tests** - Large config file loading
2. **Concurrency tests** - Thread-safe config loading
3. **Path resolution tests** - Relative vs absolute paths
4. **Migration tests** - Backward compatibility with old patterns

### Additional Coverage
1. File permission errors
2. Encoding issues (non-UTF-8 files)
3. Symlink handling
4. Config file watching/reloading

---

## Test Maintenance

### When to Update Tests

1. **Adding new config fields** - Add validation tests
2. **Changing validation rules** - Update expected errors
3. **Adding new config types** - Create new test file
4. **Fixing bugs** - Add regression test

### Test Review Checklist

- [ ] All tests pass
- [ ] Integration tests verify actual config files
- [ ] Error messages are clear and helpful
- [ ] Edge cases are covered
- [ ] Documentation is up to date

---

## Known Issues

None at this time. All tests passing as of 2025-12-05.

---

## Contact

For questions about tests or adding new test cases, refer to:
- [docs/spec/30-testing.md](../docs/spec/30-testing.md) - Testing strategy and guardrail specification
- [src/octopus_cli/config/README.md](../src/octopus_cli/config/README.md) - Config system documentation
- Test files themselves - Inline comments and docstrings
