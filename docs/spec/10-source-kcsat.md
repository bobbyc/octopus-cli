# Source: KCSAT family (`swim*.kcsat.org`)

Five web sites use the same score search software. The system uses one handler class and one CLI factory for all five sites.

| Site | Organization | CLI group | Alias | Source key | Handler class |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `https://swim.kcsat.org` | 高雄市水上運動發展協會 (Kaohsiung Water Sports Development Association) | `oc kcsat` | — | `kaohsiung` | `KCSATKaohsiungAPIHandler` |
| `https://swim4.kcsat.org` | 夢想體育學院 (Dream Academy of Sports) | `oc das` | `oc swim4` | `dream` | `KCSATDreamSportsSchoolAPIHandler` |
| `https://swim6.kcsat.org` | 臺中市中等學校運動會 (Taichung Middle School Games) | `oc tcmss` | `oc swim6` | `tcs` | `KCSATTaichungSchoolSportsAPIHandler` |
| `https://swim7.kcsat.org` | 高雄市中等學校運動會 (Kaohsiung Middle School Games) | `oc khmss` | `oc swim7` | `khs` | `KCSATKaohsiungSchoolSportsAPIHandler` |
| `https://swim8.kcsat.org` | 臺中市體育總會游泳委員會 (Taichung Swimming Committee) | `oc tcsa` | `oc swim8` | `taichung` | `KCSATTaichungAPIHandler` |

| Item | Value |
| :--- | :--- |
| Access method | HTML page (meet list) and form POST endpoints that return JSON or HTML |
| Code | `crawler/kcsat.py`, `cli/kcsat.py` |

## 1. Endpoints and request flow

| Step | Request | Form fields | Response |
| :--- | :--- | :--- | :--- |
| 1. Meets | `GET <base>/score_search` | — | HTML with `<select name="search_game_filter">` |
| 2. Levels (級別) | `POST <base>/game/get_game_level` | `i=<meet id>` [, `ipc_g=<group>`] | JSON `{"result": true, "select": "<option…>"}` |
| 3. Events (項目) | `POST <base>/game/get_game_event` | `i=<meet id>`, `ei=<level id>` [, `ipc_g`] | JSON `{"result": true, "select": "<option…>"}` |
| 4. Results | `POST <base>/game/get_search_result` | `i=<meet id>`, `li=<level id>`, `ei=<event id>` [, `ipc_g`] | HTML with two tables |

The first request also sets the session cookie (`ci_session`). The handler sends the next requests in the same session.

## 2. Requirements

### 2.1 Handler

- **REQ-KCSAT-001**: The class `KCSATAPIHandler(base_url)` removes a trailing `/` from `base_url`. It uses `<base>/score_search` as the session start URL.
- **REQ-KCSAT-002**: The method `get_competitions()` raises `ValueError` when the page has no meet.
- **REQ-KCSAT-003**: The methods `get_levels()` and `get_events()` return an empty list when the JSON field `result` is false.
- **REQ-KCSAT-004**: The method `get_results()` returns `None` when the response is empty.
- **REQ-KCSAT-005**: With `cache_dir`, only the `score_search` GET is cached. The POST requests are not cached.

### 2.2 Parsers

- **REQ-KCSAT-010**: The function `parse_competitions_from_html()` reads `<select name="search_game_filter">`. It ignores the option with value `0`.
- **REQ-KCSAT-011**: The functions `parse_levels_from_select()` and `parse_events_from_select()` read all `<option>` elements. They ignore the value `0`.
- **REQ-KCSAT-012**: The function `parse_results_from_html()` uses the second table. It returns `None` when the page has fewer than two tables.
- **REQ-KCSAT-013**: The parser ignores rows where all cells are empty. The first remaining row is the header.
- **REQ-KCSAT-014**: The parser keeps only data rows with the same cell count as the header. It returns `None` when no data row remains.
- **REQ-KCSAT-015**: The function `parse_site_name_from_html()` uses the first meet name without a year prefix (`<n>年`, `<n>學年度`, `<n>學年`, `<n>年度`). It removes `游泳比賽`, `(游泳項目)` and `（游泳項目）`. Else it uses the `<title>`.

### 2.3 Standard schema conversion

The source result table has the columns `名次`, `比賽成績`, `運動員`, `泳隊名稱`, `備註`.

- **REQ-KCSAT-020**: The function `kcsat_convert_to_standard_schema()` renames `運動員`→`姓名` and `泳隊名稱`→`單位名稱`.
- **REQ-KCSAT-021**: The function removes normal and full-width spaces from the level name. It writes the result to `歲級`.
- **REQ-KCSAT-022**: The function sets `項目` to the event name and `賽事` to the meet name. It adds an empty `備註` when the column does not exist.
- **REQ-KCSAT-023**: If the event name contains `-預賽`, `-決賽` or `-計時決賽`, the function sets `賽制` to `預賽`, `決賽` or `計時決賽`. It removes the suffix from `項目`.
- **REQ-KCSAT-024**: If no suffix is found, `賽制` is `""`.
- **REQ-KCSAT-025**: The function changes `800公尺` to `800公尺自由式` and `1500公尺` to `1500公尺自由式`.
- **REQ-KCSAT-026**: The function normalizes `比賽成績` with `convert_time_string()`.
- **REQ-KCSAT-027**: The output columns are `名次`, `歲級`, `項目`, `姓名`, `單位名稱`, `比賽成績`, `備註`, `賽事`, `賽制`.

### 2.4 Origin workflow

- **REQ-KCSAT-030**: The function `download_meet_to_origin()` writes `<origin>/<meet name>_<meet id>/<level name>_<level id>/<event name>_<event id>/`. It replaces `/` with `_` in each folder name.
- **REQ-KCSAT-031**: Each event folder contains `results.csv` (the source table, not normalized) and `metadata.json`.
- **REQ-KCSAT-032**: `metadata.json` contains `meet`, `competition` (same value as `meet`), `level`, `event` (each with `id` and `name`), `url` and `crawled_at` (ISO 8601).
- **REQ-KCSAT-033**: With a level filter or an event filter, the function downloads only the matching IDs.
- **REQ-KCSAT-034**: The function makes an event folder before the request. When the event has no results, the folder stays empty.
- **REQ-KCSAT-035**: The function `combine_from_origin()` reads each folder that has both `metadata.json` and `results.csv`. It converts each table to the standard schema with the names in `metadata.json`.
- **REQ-KCSAT-036**: The function `fetch_all_results()` gets all levels, events and results of one meet without the origin folder. It prints a summary.

### 2.5 CLI

- **REQ-KCSAT-040**: Each KCSAT group has the subcommands `ls` and `get`. The group option `--origin` sets the origin folder (default `origin`).
- **REQ-KCSAT-041**: `ls` lists meets. With `--meet`, it lists levels. With `--meet` and `--level`, it lists events.
- **REQ-KCSAT-042**: `get` without `--meet` downloads all meets of the site.
- **REQ-KCSAT-043**: `get --meet <id>` exits with code 1 when the meet ID does not exist.
- **REQ-KCSAT-044**: `get` writes `<output dir>/<meet name>.csv`. The file name has `/` changed to `-` and all spaces removed.
- **REQ-KCSAT-045**: `get` prints an error for a failed meet and continues with the next meet.

## 3. Output

| Command | Output |
| :--- | :--- |
| `oc <group> ls [--meet <id> [--level <id>]]` | Terminal table (`ID`, `Name`) |
| `oc <group> [--origin <dir>] get [--meet <id> [--level <id> [--event <id>]]]` | `<origin>/…/results.csv`, `metadata.json`, and `<output dir>/<meet name>.csv` (UTF-8) |

## 4. Known limits

- **Known issue**: `combine_from_origin()` reads the whole meet folder. With `--level` or `--event`, the output also contains events from earlier downloads in the same folder.
- **Known issue**: `combine_from_origin()` reads `results.csv` with type inference. A time such as `31.50` becomes the number `31.5`. The time normalizer then reads it again as text.
- **Known issue**: `combine_from_origin()` does not sort the folders. The row order depends on the file system.
- **Known issue**: The option name is `--origin` for KCSAT. The other groups use `--origin-dir`. The option must come before the subcommand (`oc kcsat --origin <dir> get`).
- `--cache-dir` has a small effect, because POST responses are not cached (REQ-KCSAT-005).
- The `ipc_g` field is supported in the Python API. The CLI does not use it.

## 5. Related tests

| Test file | Subject |
| :--- | :--- |
| `test/test_kcsat_parser.py` | Dataclasses, parsers, schema conversion (swim8 fixtures) |
| `test/test_kcsat_kaohsiung_parser.py` | swim fixtures |
| `test/test_kcsat_swim6_parser.py` | swim6 fixtures |
| `test/test_kcsat_swim7_parser.py` | swim7 fixtures |
| `test/test_kcsat_origin.py` | Origin download and combine |

Fixtures: `test/fixtures/kcsat/`, `test/fixtures/kcsat_kaohsiung/`, `test/fixtures/kcsat_swim6/`, `test/fixtures/kcsat_swim7/`. Each folder has a `fixture_meta.json` file that records the source of the fixtures.
