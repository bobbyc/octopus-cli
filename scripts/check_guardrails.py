#!/usr/bin/env python3
"""Repository guardrails for open-source readiness, privacy, and agent/spec hygiene.

Run directly:
    uv run python scripts/check_guardrails.py [--strict]
"""

from __future__ import annotations

import argparse
import glob
import importlib
import json
import os
import pathlib
import re
import sys
from typing import Iterable

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent

SKIP_DIRS = {
    ".git",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    "cache",
    "output",
    "dist",
    "build",
}

TEXT_EXTENSIONS = {
    ".py",
    ".md",
    ".txt",
    ".json",
    ".yml",
    ".yaml",
    ".toml",
    ".ini",
    ".html",
    ".htm",
    ".csv",
    ".sh",
}

# Construct sensitive markers dynamically so this script does not self-trigger.
FORBIDDEN_LITERALS = (
    "bobby" + "_chien",
    "ntu" + "eees",
    "swim-" + "table",
    "國" + "北附",
    "國" + "北實",
    "國" + "北教",
    "龍" + "門",
)

LOCAL_PATH_RES = (
    ("macOS user path", re.compile(r"(?<![A-Za-z0-9.])" + "/Us" + r"ers/[A-Za-z0-9._-]+")),
    ("Linux user path", re.compile(r"(?<![A-Za-z0-9.:/])" + "/ho" + r"me/[a-z_][a-z0-9_-]*/")),
    ("Windows user path", re.compile(r"C:\\" + "Us" + r"ers\\[A-Za-z0-9._-]+")),
)

ALLOWED_EMAIL_DOMAINS = {
    "example.org",
    "example.com",
    "users.noreply.github.com",
}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
TW_MOBILE_RE = re.compile(r"(?<!\d)09\d{2}[- ]?\d{3}[- ]?\d{3}(?!\d)|(?<!\d)09\d{8}(?!\d)")
SECRET_RES = (
    ("private key header", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("AWS key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b")),
)
MD_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def iter_repo_files(root: pathlib.Path) -> Iterable[pathlib.Path]:
    """Yield text files inside the repository, skipping ignored/generated directories."""
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [
            d for d in sorted(dirnames)
            if d not in SKIP_DIRS and not d.endswith(".egg-info")
        ]
        for fname in sorted(filenames):
            p = pathlib.Path(dirpath) / fname
            if p.suffix.lower() in TEXT_EXTENSIONS or fname in {"LICENSE", "Makefile"}:
                yield p


def check_privacy_and_secrets(root: pathlib.Path) -> list[str]:
    """Check repository files for local paths, personal data, and secret patterns."""
    errors: list[str] = []
    for path in iter_repo_files(root):
        rel = path.relative_to(root).as_posix()
        try:
            content = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            continue

        for lineno, line in enumerate(content.splitlines(), 1):
            for lit in FORBIDDEN_LITERALS:
                if lit in line:
                    errors.append(f"{rel}:{lineno}: forbidden literal {lit!r}")

            for label, pat in LOCAL_PATH_RES:
                if pat.search(line):
                    errors.append(f"{rel}:{lineno}: possible {label}")

            for m in EMAIL_RE.finditer(line):
                domain = m.group(1).lower()
                if domain not in ALLOWED_EMAIL_DOMAINS:
                    errors.append(f"{rel}:{lineno}: non-placeholder email domain {domain!r}")

            if TW_MOBILE_RE.search(line):
                errors.append(f"{rel}:{lineno}: possible Taiwanese mobile number")

            for label, pat in SECRET_RES:
                if pat.search(line):
                    errors.append(f"{rel}:{lineno}: possible {label}")

    lock_path = root / "uv.lock"
    if lock_path.exists():
        for lineno, line in enumerate(lock_path.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip().startswith("url = "):
                if "pypi.org" not in line and "files.pythonhosted.org" not in line:
                    errors.append(f"uv.lock:{lineno}: non-PyPI URL {line.strip()}")

    return errors


def check_required_files(root: pathlib.Path, strict: bool = False) -> list[str]:
    """Verify open-source community files, agent instructions, and repo hygiene."""
    errors: list[str] = []
    required = [
        "LICENSE",
        "README.md",
        "AGENTS.md",
        "CLAUDE.md",
        "SECURITY.md",
        "CONTRIBUTING.md",
        "CODE_OF_CONDUCT.md",
        "pyproject.toml",
        ".gitignore",
        "docs/spec/README.md",
    ]
    for rel in required:
        if not (root / rel).exists():
            errors.append(f"missing required file: {rel}")

    agents = root / "AGENTS.md"
    claude = root / "CLAUDE.md"
    if agents.exists() and claude.exists():
        if claude.resolve() != agents.resolve():
            if claude.read_text(encoding="utf-8") != agents.read_text(encoding="utf-8"):
                errors.append("CLAUDE.md does not point to or match AGENTS.md")

    if strict:
        for p in root.rglob(".DS_Store"):
            if ".venv" not in p.parts and ".git" not in p.parts:
                errors.append(f"stray .DS_Store file: {p.relative_to(root)}")

    return errors


def check_markdown_links(root: pathlib.Path) -> list[str]:
    """Verify relative markdown links in top-level docs and specs point to existing files."""
    errors: list[str] = []
    targets = [
        root / "README.md",
        root / "AGENTS.md",
        root / "CONTRIBUTING.md",
        root / "SECURITY.md",
    ]
    spec_dir = root / "docs" / "spec"
    if spec_dir.exists():
        targets.extend(sorted(spec_dir.glob("*.md")))

    for md_file in targets:
        if not md_file.exists():
            continue
        rel = md_file.relative_to(root).as_posix()
        text = md_file.read_text(encoding="utf-8")
        in_code_block = False
        for lineno, line in enumerate(text.splitlines(), 1):
            if line.strip().startswith("```"):
                in_code_block = not in_code_block
                continue
            if in_code_block:
                continue
            for m in MD_LINK_RE.finditer(line):
                href = m.group(1).strip()
                if not href or href.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                file_part = href.split("#", 1)[0]
                if not file_part:
                    continue
                resolved = (md_file.parent / file_part).resolve()
                if not resolved.exists():
                    errors.append(f"{rel}:{lineno}: broken link {href!r}")

    return errors


def check_examples_configs(root: pathlib.Path) -> list[str]:
    """Validate that all example configs load cleanly with octopus_cli.config.load_config."""
    errors: list[str] = []
    sys.path.insert(0, str(root / "src"))
    from octopus_cli.config import load_config

    example_files = sorted(glob.glob(str(root / "examples" / "**" / "*.json"), recursive=True))
    if not example_files:
        return ["no example config files found under examples/"]

    for cfg_path in example_files:
        try:
            load_config(cfg_path)
        except Exception as exc:
            rel = pathlib.Path(cfg_path).relative_to(root).as_posix()
            errors.append(f"{rel}: failed to load example config: {exc}")
    return errors


def check_cli_and_specs(root: pathlib.Path) -> list[str]:
    """Verify all CLI command groups load, respond to --help, and appear in spec docs."""
    errors: list[str] = []
    sys.path.insert(0, str(root / "src"))
    from typer.testing import CliRunner
    from octopus_cli.cli.main import app

    runner = CliRunner()
    res = runner.invoke(app, ["--help"])
    if res.exit_code != 0:
        errors.append(f"`oc --help` exited with {res.exit_code}: {res.output}")

    cli_ref = root / "docs" / "spec" / "01-cli-reference.md"
    cli_ref_text = cli_ref.read_text(encoding="utf-8") if cli_ref.exists() else ""
    if not cli_ref.exists():
        errors.append("missing spec file: docs/spec/01-cli-reference.md")

    for group in app.registered_groups:
        name = group.name
        if not name:
            continue
        gres = runner.invoke(app, [name, "--help"])
        if gres.exit_code != 0:
            errors.append(f"`oc {name} --help` exited with {gres.exit_code}")
        if cli_ref.exists() and f"`{name}`" not in cli_ref_text and f"oc {name}" not in cli_ref_text:
            errors.append(f"CLI group `{name}` is not documented in docs/spec/01-cli-reference.md")

    return errors


def run_all(root: pathlib.Path = REPO_ROOT, strict: bool = False) -> dict[str, list[str]]:
    """Run all guardrail categories and return a dict of category -> error list."""
    return {
        "privacy": check_privacy_and_secrets(root),
        "required_files": check_required_files(root, strict=strict),
        "markdown_links": check_markdown_links(root),
        "examples_configs": check_examples_configs(root),
        "cli_and_specs": check_cli_and_specs(root),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run repository guardrails.")
    parser.add_argument("--strict", action="store_true", help="Enable strict filesystem hygiene checks.")
    args = parser.parse_args(argv)

    results = run_all(REPO_ROOT, strict=args.strict)
    total_errors = 0
    for category, errors in results.items():
        status = "PASS" if not errors else f"FAIL ({len(errors)})"
        print(f"[{status}] {category}")
        for err in errors:
            print(f"  - {err}")
        total_errors += len(errors)

    return 1 if total_errors > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
