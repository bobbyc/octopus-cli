# Source: KMAF (高雄市體育總會游泳委員會)

| Item | Value |
| :--- | :--- |
| Organization | Kaohsiung Municipal Athletics Federation, swimming committee (高雄市體育總會游泳委員會) |
| Query URL | `http://kcc.nowforyou.com/register/gameeventqry.asp` |
| Access method | Classic ASP HTML page. Each step is a form POST to the same URL. |
| CLI group | `oc kmaf` (subcommands `ls`, `get`) |
| Code | `crawler/kmaf.py`, `cli/kmaf.py` |

## 1. Request flow

| Step | Request | Form fields | Parsed element |
| :--- | :--- | :--- | :--- |
| 1. Competitions | `GET gameeventqry.asp` | — | `<select name="xgameno">` |
| 2. Levels (組別) | `POST gameeventqry.asp` | `xgameno=<competition>` | `<select name="xclassno">` |
| 3. Events (項目) | `POST gameeventqry.asp` | `xgameno`, `xclassno=<level>` | `<select name="xplayno">` |
| 4. Results | `POST gameeventqry.asp` | `xgameno`, `xclassno`, `xplayno=<event>`, `xpre=2`, `xorderkey=3`, `xgameevent=查詢` | Table with class `data1` |

The field `xpre` selects the round: `1` = preliminary, `2` = final. The field `xorderkey` selects the sort order: `1` = event number, `2` = team, `3` = rank.

## 2. Requirements

### 2.1 Handler

- **REQ-KMAF-001**: The class `KMAFAPIHandler` uses `gameeventqry.asp` as the session start URL. The session keeps the ASP cookie between steps.
- **REQ-KMAF-002**: The method `get_competitions()` raises `ValueError` when the page has no competition.
- **REQ-KMAF-003**: The class `Query` has the default `pre_or_final="2"`. The CLI always queries the final round.
- **REQ-KMAF-004**: The results request sends `xorderkey=3` (sort by rank) and `xgameevent=查詢`.
- **REQ-KMAF-005**: With `cache_dir`, only the first GET is cached. The POST requests are not cached.

### 2.2 Parsers

- **REQ-KMAF-010**: The select parser ignores options with an empty value.
- **REQ-KMAF-011**: The event parser removes options whose name contains `積分統計` (points summary) or `獎牌統計` (medal summary).
- **REQ-KMAF-012**: The results parser examines each table with class `data1`. If no such table exists, it examines each table that contains `名次`.
- **REQ-KMAF-013**: The header row is the first row that contains a cell `名次` and more than 3 cells. The search form table does not have such a row.
- **REQ-KMAF-014**: The parser keeps only data rows with the same cell count as the header. It returns the first table that has data rows.
- **REQ-KMAF-015**: The source columns are `名次`, `項目`, `單位`, `選手`, `比賽成績`, `備註`, `＊`.

### 2.3 Standard schema conversion

- **REQ-KMAF-020**: The function `kmaf_convert_to_standard_schema()` renames `選手`→`姓名` and `單位`→`單位名稱`.
- **REQ-KMAF-021**: The function replaces the source `項目` with the event name from the event list.
- **REQ-KMAF-022**: The function sets `歲級` to the level name and `賽事` to the competition name.
- **REQ-KMAF-023**: The function delegates to `standardize_result_df()`, sets `賽制="決賽"`, and returns the nine standard columns: `名次`, `歲級`, `項目`, `姓名`, `單位名稱`, `比賽成績`, `備註`, `賽事`, `賽制`.
- **REQ-KMAF-024**: The function normalizes `比賽成績` with `convert_time_string()`.
- **REQ-KMAF-025**: The function sorts rows by numeric `名次`. Rows with a non-numeric rank go to the end.

### 2.4 CLI

- **REQ-KMAF-030**: `oc kmaf ls` lists competitions. `oc kmaf ls --competition <id>` lists all levels and events of the competition in one table (`Level`, `Event`).
- **REQ-KMAF-031**: `oc kmaf get` without options gets the first competition in the list (the latest competition).
- **REQ-KMAF-032**: `oc kmaf get --competition <id>` exits with code 1 when the ID does not exist.
- **REQ-KMAF-033**: `oc kmaf get --all` gets all competitions.
- **REQ-KMAF-034**: The command writes `<output dir>/<competition name>.csv` (UTF-8). It changes `/` to `-` and removes spaces in the file name.

## 3. Output

| Command | Output |
| :--- | :--- |
| `oc kmaf ls [--competition <id>]` | Terminal table |
| `oc kmaf get [--competition <id> \| --all]` | `<output dir>/<competition name>.csv`, 9 columns |

## 4. Known limits

- **Known issue**: In `oc kmaf ls --competition <id>`, the "not found" exit is inside a `try … except Exception: pass` block. `typer.Exit` is an `Exception`, so the command continues with an unknown ID.
- **Known issue**: The option `--latest` has the default `True` and has no effect. The command gets the latest competition when no other option is given.
- Preliminary results (`xpre=1`) are not collected by the CLI.
- There is no origin workflow and no fixture support in the CLI.
- The site uses `http`, not `https`.

## 5. Related tests

| Test file | Subject |
| :--- | :--- |
| `test/test_kmaf_parser.py` | Select parsers, results parser, schema conversion |

Fixtures: `test/fixtures/kmaf/step1_home.html`, `step2_levels.html`, `step3_events.html`, `step4_results.html`.
