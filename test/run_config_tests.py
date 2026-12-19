#!/usr/bin/env python3
"""Simple test runner for config module tests (no pytest required)."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from octopus_cli.config import (
    MergeConfig,
    MergeSettings,
    PersonalRecordsConfig,
    load_config,
    detect_config_type,
    TournamentInfo,
    PersonalBestSettings,
    TeamReportSettings,
    ConfigNotFoundError,
    ConfigValidationError,
    ConfigSchemaError
)


def test_exceptions():
    """Test exception classes."""
    print("Testing exceptions...")

    # Test ConfigNotFoundError
    try:
        raise ConfigNotFoundError("/test/path")
    except ConfigNotFoundError as e:
        assert e.path == "/test/path"
        assert "/test/path" in str(e)

    # Test ConfigValidationError
    try:
        raise ConfigValidationError("Test error", field="test.field")
    except ConfigValidationError as e:
        assert e.field == "test.field"
        assert "test.field" in str(e)

    # Test ConfigSchemaError
    try:
        raise ConfigSchemaError("Schema problem")
    except ConfigSchemaError as e:
        assert "Schema problem" in str(e)

    print("  ✓ All exception tests passed")


def test_merge_settings():
    """Test MergeSettings validation."""
    print("Testing MergeSettings...")

    # Valid settings
    settings = MergeSettings(
        name="test",
        glob_csv="*.csv",
        output_dir="output",
        columns=["col1", "col2"]
    )
    assert settings.name == "test"
    assert settings.team_filter == {}

    # Empty name should raise error
    try:
        MergeSettings(name="", glob_csv="*.csv", output_dir="out", columns=["col"])
        assert False, "Should have raised ConfigValidationError"
    except ConfigValidationError as e:
        assert "name" in str(e).lower()

    # Empty columns should raise error
    try:
        MergeSettings(name="test", glob_csv="*.csv", output_dir="out", columns=[])
        assert False, "Should have raised ConfigValidationError"
    except ConfigValidationError:
        pass

    print("  ✓ All MergeSettings tests passed")


def test_tournament_info():
    """Test TournamentInfo validation."""
    print("Testing TournamentInfo...")

    # Valid date
    info = TournamentInfo(date="2025-01-15")
    assert info.date == "2025-01-15"

    # Invalid date format should raise error
    try:
        TournamentInfo(date="2025/01/15")
        assert False, "Should have raised ConfigValidationError"
    except ConfigValidationError as e:
        assert "date" in str(e).lower()

    # Empty date should raise error
    try:
        TournamentInfo(date="")
        assert False, "Should have raised ConfigValidationError"
    except ConfigValidationError:
        pass

    print("  ✓ All TournamentInfo tests passed")


def test_merge_config_from_dict():
    """Test MergeConfig.from_dict()."""
    print("Testing MergeConfig.from_dict()...")

    # Valid config
    data = {
        "cache": True,
        "cache_dir": "test_cache",
        "merge": {
            "name": "test",
            "glob_csv": "*.csv",
            "output_dir": "output",
            "columns": ["col1", "col2"]
        }
    }

    config = MergeConfig.from_dict(data)
    assert config.cache is True
    assert config.cache_dir == "test_cache"
    assert config.merge.name == "test"

    # Missing merge section should raise error
    try:
        MergeConfig.from_dict({"cache": False})
        assert False, "Should have raised ConfigSchemaError"
    except ConfigSchemaError as e:
        assert "merge" in str(e).lower()

    print("  ✓ All MergeConfig.from_dict() tests passed")


def test_merge_config_from_file():
    """Test MergeConfig.from_file()."""
    print("Testing MergeConfig.from_file()...")

    fixture_path = Path(__file__).parent / "fixtures" / "config" / "valid_merge_config.json"

    if fixture_path.exists():
        config = MergeConfig.from_file(str(fixture_path))
        assert config.merge.name == "測試賽事"
        assert config.merge.glob_csv == "*.csv"
        assert len(config.merge.columns) == 8
        print("  ✓ MergeConfig.from_file() test passed")
    else:
        print("  ⚠ Skipped (fixture not found)")


def test_personal_records_config_from_dict():
    """Test PersonalRecordsConfig.from_dict()."""
    print("Testing PersonalRecordsConfig.from_dict()...")

    data = {
        "cache": False,
        "tournaments": {
            "114測試": {"date": "2025-01-15"}
        },
        "records": {
            "pb": {
                "generate_report": True,
                "lookup_csv": ["file.csv"],
                "included_teams": ["team1"],
                "report_html": "template.html",
                "report_css": "style.css",
                "report_banner": "banner.png",
                "report_dir": "reports"
            }
        },
        "report": {}
    }

    config = PersonalRecordsConfig.from_dict(data)
    assert "114測試" in config.tournaments
    assert config.tournaments["114測試"].date == "2025-01-15"
    assert "pb" in config.records
    assert config.records["pb"].generate_report is True

    print("  ✓ All PersonalRecordsConfig.from_dict() tests passed")


def test_personal_records_config_from_file():
    """Test PersonalRecordsConfig.from_file()."""
    print("Testing PersonalRecordsConfig.from_file()...")

    fixture_path = Path(__file__).parent / "fixtures" / "config" / "valid_personal_records_config.json"

    if fixture_path.exists():
        config = PersonalRecordsConfig.from_file(str(fixture_path))
        assert config.cache is True
        assert len(config.tournaments) == 2
        assert "pb" in config.records
        assert "測試學校A" in config.report
        print("  ✓ PersonalRecordsConfig.from_file() test passed")
    else:
        print("  ⚠ Skipped (fixture not found)")


def test_detect_config_type():
    """Test detect_config_type()."""
    print("Testing detect_config_type()...")

    merge_fixture = Path(__file__).parent / "fixtures" / "config" / "valid_merge_config.json"
    pr_fixture = Path(__file__).parent / "fixtures" / "config" / "valid_personal_records_config.json"

    if merge_fixture.exists():
        config_type = detect_config_type(str(merge_fixture))
        assert config_type == "merge"

    if pr_fixture.exists():
        config_type = detect_config_type(str(pr_fixture))
        assert config_type == "personal_records"

    print("  ✓ All detect_config_type() tests passed")


def test_load_config():
    """Test load_config() auto-detection."""
    print("Testing load_config()...")

    merge_fixture = Path(__file__).parent / "fixtures" / "config" / "valid_merge_config.json"
    pr_fixture = Path(__file__).parent / "fixtures" / "config" / "valid_personal_records_config.json"

    if merge_fixture.exists():
        config = load_config(str(merge_fixture))
        assert isinstance(config, MergeConfig)
        assert config.merge.name == "測試賽事"

    if pr_fixture.exists():
        config = load_config(str(pr_fixture))
        assert isinstance(config, PersonalRecordsConfig)
        assert len(config.tournaments) == 2

    print("  ✓ All load_config() tests passed")


def test_actual_configs():
    """Test loading actual config files from project."""
    print("Testing actual config files...")

    base_path = Path(__file__).parent.parent

    # Test merge configs
    merge_paths = [
        "examples/merge/config.json",
    ]

    for path in merge_paths:
        full_path = base_path / path
        if full_path.exists():
            config = load_config(str(full_path))
            assert isinstance(config, MergeConfig)
            assert config.merge.name
            print(f"  ✓ Loaded {path}")

    # Test personal records config
    pr_path = base_path / "examples/personal-records/config.json"
    if pr_path.exists():
        config = load_config(str(pr_path))
        assert isinstance(config, PersonalRecordsConfig)
        assert len(config.tournaments) > 0
        print(f"  ✓ Loaded examples/personal-records/config.json")


def main():
    """Run all tests."""
    print("=" * 80)
    print("Config Module Test Suite")
    print("=" * 80)
    print()

    tests = [
        test_exceptions,
        test_merge_settings,
        test_tournament_info,
        test_merge_config_from_dict,
        test_merge_config_from_file,
        test_personal_records_config_from_dict,
        test_personal_records_config_from_file,
        test_detect_config_type,
        test_load_config,
        test_actual_configs,
    ]

    failed = []

    for test in tests:
        try:
            test()
        except Exception as e:
            print(f"  ✗ {test.__name__} FAILED: {e}")
            failed.append(test.__name__)

    print()
    print("=" * 80)

    if failed:
        print(f"✗ {len(failed)} test(s) failed:")
        for name in failed:
            print(f"  - {name}")
        return 1
    else:
        print(f"✓ All {len(tests)} test suites passed!")
        return 0


if __name__ == "__main__":
    sys.exit(main())
