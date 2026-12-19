# System Overview

| Item | Value |
| :--- | :--- |
| Package name | `octopus-cli` |
| CLI command | `oc` |
| Python requirement | `>=3.10` |
| License | MIT (no maintenance guarantee) |
| Entry point | `octopus_cli.cli.main:app` |

## 1. Purpose

`octopus-cli` gets public swimming competition results from Taiwanese sports web sites and PDF files.
The system parses the source data into structured tables and writes CSV files.
Users can also run utility scripts to merge CSV files and build personal or team reports.

## 2. Scope and non-goals

### 2.1 Scope

- **REQ-GEN-001**: The system provides a command-line interface named `oc` built with Typer and Rich.
- **REQ-GEN-002**: The system supports twelve data source families: `ctsa`, `tps`, `tpds`, `tpes`, `tpesa`, `kcsat` (and aliases), `kmaf`, `tsa`, `ntcs`, `tycs`, `xports`, `zmax` and `lion`.
- **REQ-GEN-003**: The system converts source HTML, JSON, Google Sheets and PDF tables into CSV files.
- **REQ-GEN-004**: The system keeps parsing functions separate from network calls so tests run offline.
- **REQ-GEN-005**: The system supports optional local caching (`cache_dir`) and offline fixture directories (`fixture_dir`) on supported sources.

### 2.2 Non-goals

- **REQ-GEN-010**: The system has no full-screen Terminal User Interface (TUI). Output uses Rich terminal tables, progress bars and plain text.
- **REQ-GEN-011**: The system does not include code to bypass logins, CAPTCHAs, rate limits or site access controls.
- **REQ-GEN-012**: The system does not host crawled data or guarantee that external web site data is accurate or current.

## 3. Architecture

The package `src/octopus_cli` has four layers:

```text
src/octopus_cli/
  cli/        Typer sub-applications, one file per source, registered in cli/main.py
  crawler/    HTTP session handlers, HTML/JSON/Google Sheet parsers, time normalization
  tool/       PDF table converters and DataFrame merge helpers
  config/     Typed dataclasses, validation and auto-detection for config.json files
  *.py        Standalone scripts for CSV merge, handbook merge and report generation
```

### 3.1 Data flow

```mermaid
flowchart LR
    Src["Public Source (HTML / JSON / PDF / Sheet)"] --> Fetch["Handler or Converter (crawler / tool)"]
    Cache["Local Cache or Fixture"] --> Fetch
    Fetch --> Parse["Pure Parse Functions"]
    Parse --> Norm["Schema and Time Normalization"]
    Norm --> Csv["Standard CSV Files"]
    Csv --> Utils["Utility Scripts (merge / reports)"]
```

- **REQ-GEN-020**: Modules in `cli/` delegate network requests and parsing to modules in `crawler/` or `tool/`.
- **REQ-GEN-021**: `SessionAPIHandler` in `crawler/session_api.py` provides persistent `requests.Session` cookies and optional file caching for HTTP handlers.
- **REQ-GEN-022**: Modules in `config/` validate JSON configuration files before report or merge scripts use them.

## 4. Dependencies

The package declares runtime dependencies in `pyproject.toml`:

- `typer` and `rich` for CLI parsing and terminal formatting.
- `pandas` for DataFrame processing and CSV export.
- `beautifulsoup4`, `lxml` and `html5lib` for HTML parsing.
- `requests` for HTTP transport.
- `pydantic` (listed in project dependencies).
- `pdfplumber` for PDF table extraction.
- `pdfkit` for HTML-to-PDF rendering in `ctsa_personal_report.py` (requires external `wkhtmltopdf` binary at runtime).
