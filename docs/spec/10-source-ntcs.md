# Source: NTCS (新北市體育總會)

| Item | Value |
| :--- | :--- |
| Organization | New Taipei City Sports (新北市體育總會 / 小學運動會) |
| Base URL template | `https://sports.spnet.tw/stutea<year>` |
| Access method | PHP HTML pages (`GET`) |
| CLI group | `oc ntcs` (subcommands `ls`, `get`) |
| Code | `crawler/ntcs.py`, `cli/ntcs.py` |

## 1. Endpoints and request flow

| Step | Request | Target element |
| :--- | :--- | :--- |
| 1. Check year | `GET /CMprocess.php` | HTTP status `200` |
| 2. Groups | `GET /CMprocess.php` | Links to `qryprocess.php` with `mCat=游泳` and `mZu=<group>` |
| 3. Events | `GET /qryprocess.php?mDate=全部&mCat=游泳&mZu=<group>` | Table header containing `項目`; links to `qrydetailP.php?mitem=<id>` |
| 4. Results | `GET /qrydetailP.php?mitem=<mitem>` | Table row containing `姓名` and `成績` or `決賽成績` |

## 2. Requirements

### 2.1 Handler and parsers

- **REQ-NTCS-001**: `NTCSAPIHandler` formats `base_url` as `https://sports.spnet.tw/stutea{year}` (default `year="114"`).
- **REQ-NTCS-002**: `validate()` sends `GET` to `CMprocess.php` and returns `True` only when HTTP status is `200`.
- **REQ-NTCS-003**: `get_groups()` parses `qryprocess.php` links where `mCat` equals `游泳` (or its URL-encoded form), extracts `mZu`, ignores `全部`, and falls back to `["男生組", "女生組"]` if no group is found.
- **REQ-NTCS-004**: `_parse_event_list()` reads tables whose header row contains `項目` and creates `NTCSEvent(name, mitem, group, date, time)` for each row with a `qrydetailP.php` link.
- **REQ-NTCS-005**: `_parse_result_table()` scans tables for a header row containing `姓名` and (`成績` or `決賽成績`), then extracts rows matching the header cell count using `" "` as `<br>` separator.

### 2.2 Standard schema conversion

- **REQ-NTCS-010**: `ntcs_convert_to_standard_schema()` strips whitespace from column names and maps `單位` to `單位名稱`.
- **REQ-NTCS-011**: The function uses `決賽成績` as `比賽成績` when present; otherwise it uses `參賽成績`.
- **REQ-NTCS-012**: The function extracts any trailing round type (`計時決賽`, `準決賽`, `預賽`, `決賽`) into `賽制`, then removes `event.group`, `"游泳"`, and the round suffix from `event.name` to set `項目`.
- **REQ-NTCS-013**: The function delegates to `standardize_result_df()`, returning all nine standard columns (`名次`, `歲級`, `項目`, `姓名`, `單位名稱`, `比賽成績`, `備註`, `賽事`, `賽制`) with normalized `比賽成績`.

### 2.3 CLI

- **REQ-NTCS-020**: `oc ntcs ls` probes ROC years downward from `get_current_roc_year()` for `--years-back` (default `10`). After finding at least one valid year, it stops at the first invalid year.
- **REQ-NTCS-021**: `oc ntcs get` fetches all groups and events for `--year` (default `"114"`) and writes `<output dir>/新北市<year>年小學運動會.csv` (`utf-8`).

## 3. Known limits

- There are no offline NTCS fixtures or tests in `test/` yet.
- `validate()` in `oc ntcs ls` performs live HTTP requests without `--cache-dir` or `--fixture-dir`.
