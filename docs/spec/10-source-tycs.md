# Source: TYCS (桃園市體育總會)

| Item | Value |
| :--- | :--- |
| Organization | Taoyuan City Sports (桃園市體育總會 / 桃園市中小運) |
| Base URL template | `http://search.taoyuansport.org.tw/<year>/<id>` |
| Access method | Classic ASP HTML pages (`GET` and `POST`), Big5 encoding |
| CLI group | `oc tycs` (subcommand `get`) |
| Code | `crawler/tycs.py`, `cli/tycs.py` |

## 1. Endpoints, year map and request flow

Built-in `TYCS_YEAR_MAP` in `cli/tycs.py`:

| ROC year | Default `competition_id` |
| :--- | :--- |
| `115` | `1150129mds` |
| `114` | `1140103mds` |
| `113` | `1130126mds` |
| `112` | `1120209mds` |
| `111` | `1110217mds` |

| Step | Request | Target element |
| :--- | :--- | :--- |
| 1. Groups | `GET /` | Table column range under `"游泳賽"` containing `score/scoreformat4.asp?report=<id>` links |
| 2. Events | `GET /score/scoreformat4.asp?report=<report_id>` | `<select name="Raceitemid">` options and `Runid` input/select |
| 3. Results | `POST /score/showscoreformat4.asp` | Big5-encoded form (`Raceitemid`, `Sort=2`, `Sure=確定`, `Runid`) |

## 2. Requirements

### 2.1 Handler and parsers

- **REQ-TYCS-001**: `TycsAPIHandler.fetch_html()` overrides `SessionAPIHandler.fetch_html()`, sets `response.encoding = "big5"`, and does not read or write `cache_dir`.
- **REQ-TYCS-002**: `parse_groups_from_html()` calculates column spans (`colspan`) to find the visual column range under the header `"游泳賽"`, then extracts unique `TycsGroup(name, report_id)` links from overlapping cells.
- **REQ-TYCS-003**: `parse_events_from_html()` reads `<select>` options (matching `Raceitemid`) and returns `TycsEvent(id, name, report_id)` objects for non-empty option values.
- **REQ-TYCS-004**: `get_results()` extracts `Runid` from the event form page (preferring an option containing `"決賽"` when `Runid` is a `<select>`), encodes form values to `big5` bytes, and sends `POST` to `showscoreformat4.asp`.
- **REQ-TYCS-005**: `parse_result_table()` selects the first table whose first row contains `"姓名"` and `"成績"` and returns rows whose cell count matches the header.

### 2.2 Standard schema conversion

- **REQ-TYCS-010**: `tycs_convert_to_standard_schema()` maps `單位` to `單位名稱`, `成績` to `比賽成績`, and `註記` to `備註`.
- **REQ-TYCS-011**: The function sets `賽事 = competition_name`, `歲級 = group.name`, and uses `event.name` for `項目` if no `項目` column exists.
- **REQ-TYCS-012**: The function removes all whitespace from `姓名` values.
- **REQ-TYCS-013**: The function delegates to `standardize_result_df()`, mapping `賽別` to `賽制`, and returns all nine standard columns (`名次`, `歲級`, `項目`, `姓名`, `單位名稱`, `比賽成績`, `備註`, `賽事`, `賽制`) with normalized `比賽成績`.

### 2.3 CLI

- **REQ-TYCS-020**: `oc tycs get` resolves `competition_id` from `TYCS_YEAR_MAP` when `--competition-id` is omitted; it exits with code `1` if the year is unknown.
- **REQ-TYCS-021**: `--group-filter` keeps groups whose name contains the filter string.
- **REQ-TYCS-022**: `oc tycs get` writes `<output>` (default `tycs_<year>_<competition_id>.csv`) with `utf-8-sig` encoding.

## 3. Known limits

- `TycsAPIHandler.fetch_html()` ignores `cache_dir`.
- The site uses `http`, not `https`.

## 4. Related tests

| Test file | Subject |
| :--- | :--- |
| `test/test_tycs_parser.py` | Group colspan parsing, event select parsing, result table parsing, name whitespace cleanup and schema conversion |

Fixtures: `test/fixtures/tycs/main_page.html`, `event_list_page.html`, `result_table.html`.
