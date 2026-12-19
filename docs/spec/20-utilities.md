# Utility Scripts and Tool Package

This document covers shared helpers in `src/octopus_cli/tool/` and standalone scripts under `src/octopus_cli/*.py`.

## 1. Tool package (`tool/`)

### 1.1 `tool/dataframe.py`

- **REQ-UTIL-001**: `df_merge_from_csv(tour_csv_list, columns, tour_name_pattern=None)` reads each CSV in UTF-8, optionally sets `賽事` from the filename with `tour_name_pattern` stripped, concatenates DataFrames, selects `columns`, and normalizes `比賽成績` with `df_standardize_time_record()`.
- **REQ-UTIL-002**: `df_extract_unique_names(df, filter_tours, filter_teams)` returns unique non-null `姓名` values for rows matching `filter_teams` (and `filter_tours` when non-empty).

### 1.2 `tool/pdf_converter.py` and `tool/zmax_pdf_converter.py`

- **REQ-UTIL-003**: `parse_page_selection(pages_str, total_pages)` parses 1-based page specifications (such as `"1-2,5"`, `"2-"`) into sorted 0-based page indices.
- **REQ-UTIL-004**: `BasePdfConverter._extract_raw_rows()` uses `pdfplumber` to extract non-empty table rows and strips cell whitespace.
- **REQ-UTIL-005**: `TpesaPdfConverter`, `TpesaHeatsheetConverter`, `LionHeatsheetConverter`, `LionPdfConverter` and `ZmaxPdfConverter` implement source-specific extraction documented in [10-source-tpesa.md](10-source-tpesa.md), [10-source-lion.md](10-source-lion.md) and [10-source-zmax.md](10-source-zmax.md).
- **REQ-UTIL-006**: `tool/path_safety.py` provides `sanitize_filename()` and `safe_output_path()` to strip traversal segments and keep generated files inside the target output directory.

## 2. Standalone scripts

### 2.1 `merge_csv.py` and `tpesa_merge_csv.py`

- **REQ-UTIL-010**: Both scripts read the `"merge"` section from `config.json` in the current directory and match input files with `glob_csv`.
- **REQ-UTIL-011**: `merge_csv.py` merges standard CSVs with `df_merge_from_csv()`. `tpesa_merge_csv.py` transforms each input via `tpesa_convert_tour_data()`.
- **REQ-UTIL-012**: Both scripts write `<output_dir>/<name>.csv` and, when `team_filter` is set, write `<output_dir>/<name>-<key>.csv` filtered by `單位名稱`.

### 2.2 `personal_best.py`

- **REQ-UTIL-020**: `personal_best.py` reads `"records.pb"` and `"tournaments"` from `config.json`, merges `lookup_csv`, maps tournament dates, sorts records, and prints personal records to stdout.
- **Known issue**: `personal_best.py` overwrites the extracted `swimmers` list with a hardcoded placeholder `["範例選手"]`.

### 2.3 `ctsa_personal_report.py`

- **REQ-UTIL-030**: `ctsa_personal_report.py` accepts `--config` (default `config.json`) and optional `--report-key`.
- **REQ-UTIL-031**: `group_data_by_items_events(df, name, order_items, order_meet)` builds a pivot table indexed by `項目` and columned by `賽事` using `aggfunc="max"`, fills missing values with `"---"`, and converts times via `convert_to_minutes_format()`.
- **Known issue**: `aggfunc="max"` selects the slowest string time instead of the fastest (`"min"`) when multiple times exist in one event and meet.
- **REQ-UTIL-032**: For each enabled report entry and each swimmer, the script injects the table, stylesheet, banner and title into `report_html`, builds a contained output path via `safe_output_path()`, and writes `<report_dir>/<name>.pdf` using `pdfkit` (`wkhtmltopdf`). It sets `enable-local-file-access` only when `report_css` or `report_banner` is configured.

### 2.4 `ctsa_team_report.py`

- **REQ-UTIL-040**: `ctsa_team_report.py` accepts `--meet-id`, `--team-id`, `--report-date`, `--cache-dir`, `--fixture-dir`, `--output-dir`, `--name` and `--max-pages`.
- **REQ-UTIL-041**: It uses `CTSATeamReportAPIHandler` in fixture-first order, paginates ASP.NET `GridView1` postbacks (`Page$2`, ...), and writes `<out_name>.team.csv`.

### 2.5 `tp_handbook.py`

- **REQ-UTIL-050**: `tp_handbook.py <handbook.csv> [team_name]` parses `<name>.events.csv` with `tp_handbook_parse_event_title()`, estimates event start times, standardizes `報名成績`, writes `<name>.merged.csv`, and writes `<name>.team.csv` when `team_name` is given.
