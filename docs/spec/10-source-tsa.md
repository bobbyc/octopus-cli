# Source: TSA (臺南市游泳委員會)

| Item | Value |
| :--- | :--- |
| Organization | Tainan Swimming Association (臺南市游泳委員會) |
| Base URL | `https://www.tainanswim.com.tw` |
| Access method | Classic ASP HTML pages (`GET`) |
| CLI group | `oc tsa` (subcommands `ls`, `get`) |
| Code | `crawler/tsa.py`, `cli/tsa.py` |

## 1. Endpoints and request flow

| Step | Request | Target element |
| :--- | :--- | :--- |
| 1. Competition list (page 1) | `GET /history.asp` | Links matching `history_detail.asp?id=<id>` and `<select id="JumpMenu">` |
| 2. Additional pages | `GET /history.asp?page=<n>` | Additional competition links for `n = 2..max_page` |
| 3. Event list | `GET /history_detail.asp?id=<comp_id>` | `<select id="contest_detail">` |
| 4. Event results | `GET /history_detail.asp?id=<comp_id>&g_id=<event_id>` | First table containing `單位`, `姓名`, `名次`, `比賽成績` |

## 2. Requirements

### 2.1 Handler

- **REQ-TSA-001**: `TSAAPIHandler` inherits from `SessionAPIHandler` with `base_url = "https://www.tainanswim.com.tw"`.
- **REQ-TSA-002**: `fetch_html()` forces `response.encoding = "utf-8"` before reading `response.text`.
- **REQ-TSA-003**: `fetch_html()` checks `cache_dir` before making a network GET request and writes fetched HTML to cache.
- **REQ-TSA-004**: `get_competitions()` parses page 1, reads `total_pages` from `JumpMenu`, fetches pages `2..total_pages`, and deduplicates competitions by `id`.

### 2.2 Parsers

- **REQ-TSA-010**: `parse_competitions_from_html()` extracts `(id, name)` from `<a>` tags whose `href` contains `history_detail.asp?id=`.
- **REQ-TSA-011**: `parse_events_from_select()` reads `<select id="contest_detail">`, ignores empty values and `"0"`, and splits `<order>-<level> <event name>`.
- **REQ-TSA-012**: If an option text does not match `^(\d+)-(.+?)\s+(.+)$`, `parse_events_from_select()` stores the full text as `name`, `""` as `level_name`, and `0` as `order_id`.
- **REQ-TSA-013**: `parse_total_pages_from_html()` returns the maximum integer option value in `<select id="JumpMenu">`, or `1` when absent.
- **REQ-TSA-014**: `parse_results_from_html()` finds the first table whose first row has `<= 20` cells and contains `單位`, `姓名`, `名次`, `比賽成績`.
- **REQ-TSA-015**: `parse_results_from_html()` skips rows whose cell count differs from the header or whose cells are all empty. For `姓名` cells, it joins text nodes with `" "` so multi-line relay names stay separated.

### 2.3 Standard schema conversion

- **REQ-TSA-020**: `_standardize_results()` renames `單位` to `單位名稱`, sets `歲級 = event.level_name`, `項目 = event.name`, `賽事 = competition.name`, and adds `備註 = ""` if absent.
- **REQ-TSA-021**: `_standardize_results()` clears `"99:99.99"` in `比賽成績` to `""` and normalizes times with `df_standardize_time_record()`.
- **REQ-TSA-022**: Output columns follow the nine standard columns (`名次`, `歲級`, `項目`, `姓名`, `單位名稱`, `比賽成績`, `備註`, `賽事`, `賽制`) via `standardize_result_df()`.

### 2.4 CLI

- **REQ-TSA-030**: `oc tsa ls` lists competitions. `oc tsa ls --competition <id>` lists events (`Order`, `Level`, `Event`).
- **REQ-TSA-031**: `oc tsa get` downloads the first competition by default, one ID with `--competition`, or all with `--all`, and saves `<output dir>/<competition name>.csv` (`utf-8`).

## 3. Known limits

- **Known issue**: In `oc tsa get`, `--latest` defaults to `True` and does not override `--competition` or `--all` logic.
- Source pages do not separate `賽制`, so `賽制` defaults to `""`.
- There is no `--fixture-dir` option in `oc tsa`.

## 4. Related tests

| Test file | Subject |
| :--- | :--- |
| `test/crawler/test_tsa_offline.py` | Competition list, pagination, event select, result table and schema conversion |

Fixtures: `test/fixtures/tsa/score_search.html`, `competition_detail.html`, `result_list.html`.
