# Source: XPORTS (Google Sheets)

| Item | Value |
| :--- | :--- |
| Source | Public Google Sheets spreadsheets for XPORTS meets |
| Base URL | `https://docs.google.com/spreadsheets/d/<spreadsheet_id>/edit` |
| CSV export URL | `https://docs.google.com/spreadsheets/d/<spreadsheet_id>/export?format=csv&gid=<gid>` |
| CLI group | `oc xports` (subcommand `get`) |
| Code | `crawler/xports.py`, `cli/xports.py` |

## 1. Request flow

1. `XportsCrawler.fetch_sheets_info()` gets the spreadsheet edit HTML.
2. It extracts sheet names from `docs-sheet-tab-caption` elements and sheet GIDs from `bootstrapData`, then pairs them in order.
3. For each sheet, `download_csv(gid)` fetches the Google Sheets CSV export (`UTF-8`).
4. `parse_csv_content()` parses multi-event sections inside each sheet into `XportsResult` items.

## 2. Requirements

### 2.1 Metadata and CSV download

- **REQ-XPORTS-001**: `XportsCrawler` extracts tab names via `docs-sheet-tab-caption[^>]*>([^<]+)</div>` and unique numeric GIDs (`>= 8` digits) from `bootstrapData`.
- **REQ-XPORTS-002**: If no sheets are matched, `fetch_sheets_info()` logs a warning and returns `[]` without writing files.

### 2.2 Multi-table CSV parser

- **REQ-XPORTS-010**: A row whose first cell starts with `"第"` and contains `"項"` starts a new event section (`state = 1`). The parser extracts `event_id` (`第<n>項`), `event_name`, and optional `大會紀錄:...` into `record_info`.
- **REQ-XPORTS-011**: The row immediately after a section header becomes `current_headers` (`state = 2`). An empty header at column index `1` becomes `"RELAY_TEAM"`.
- **REQ-XPORTS-012**: For individual rows (`姓名` in headers), `swimmer_name` comes from `姓名` and `team_name` from `單位`.
- **REQ-XPORTS-013**: For relay events (`"接力"` in event or sheet name) without `姓名`, `swimmer_name` comes from `單位` and `team_name` comes from `RELAY_TEAM` (or column index `1`). Rows with empty `swimmer_name` are skipped.
- **REQ-XPORTS-014**: `parse_csv_content()` converts Chinese ranks `"第一名"` through `"第十名"` into numeric strings `"1"` through `"10"`.

### 2.3 CLI output

- **REQ-XPORTS-020**: `oc xports get --spreadsheet-id <id>` normalizes `result_time` using `df_standardize_time_record()`.
- **REQ-XPORTS-021**: The command writes two UTF-8 BOM (`utf_8_sig`) CSV files:
  - Event metadata (`<output_stem>_events.csv`): columns `event_id`, `age_group`, `event_name`, `record_info` (deduplicated).
  - Results (`--output`, default `xports_results.csv`): unified nine standard columns (`名次`, `歲級`, `項目`, `姓名`, `單位名稱`, `比賽成績`, `備註`, `賽事`, `賽制`) via `standardize_result_df()`.

## 3. Known limits

- Source sheets do not provide `賽事` or `賽制`, so both default to `""`.
- `fetch_sheets_info()` assumes UI tab order matches `bootstrapData` GID order.

## 4. Related tests

| Test file | Subject |
| :--- | :--- |
| `test/test_xports_parser.py` | Multi-section CSV parsing, relay header handling and rank mapping |
