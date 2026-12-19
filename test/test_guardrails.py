"""Guardrail and harness tests for privacy, packaging, CLI smoke checks, and examples."""

import importlib
import pathlib
import sys
from typer.testing import CliRunner

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from octopus_cli.cli.main import app
from scripts.check_guardrails import (
    REPO_ROOT,
    check_cli_and_specs,
    check_examples_configs,
    check_markdown_links,
    check_privacy_and_secrets,
    check_required_files,
)


def test_no_sensitive_data_or_secrets():
    errors = check_privacy_and_secrets(REPO_ROOT)
    assert errors == [], "Privacy/secret guardrail failures:\n" + "\n".join(errors)


def test_required_open_source_files_present():
    errors = check_required_files(REPO_ROOT, strict=False)
    assert errors == [], "Required file failures:\n" + "\n".join(errors)


def test_example_configs_load_cleanly():
    errors = check_examples_configs(REPO_ROOT)
    assert errors == [], "Example config failures:\n" + "\n".join(errors)


def test_all_src_modules_import_cleanly():
    src_pkg = REPO_ROOT / "src" / "octopus_cli"
    for py_file in sorted(src_pkg.rglob("*.py")):
        rel = py_file.relative_to(REPO_ROOT / "src")
        parts = list(rel.parts)
        if parts[-1] == "__init__.py":
            parts = parts[:-1]
        else:
            parts[-1] = pathlib.Path(parts[-1]).stem
        mod_name = ".".join(parts)
        importlib.import_module(mod_name)


def test_cli_root_and_all_groups_help():
    runner = CliRunner()
    res = runner.invoke(app, ["--help"])
    assert res.exit_code == 0, res.output

    group_names = [g.name for g in app.registered_groups if g.name]
    assert len(group_names) > 0
    for name in group_names:
        gres = runner.invoke(app, [name, "--help"])
        assert gres.exit_code == 0, f"`oc {name} --help` failed: {gres.output}"


def test_markdown_links_resolve():
    errors = check_markdown_links(REPO_ROOT)
    assert errors == [], "Broken markdown links:\n" + "\n".join(errors)


def test_cli_groups_documented_in_spec():
    errors = check_cli_and_specs(REPO_ROOT)
    assert errors == [], "CLI/spec alignment failures:\n" + "\n".join(errors)
