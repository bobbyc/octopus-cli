# Source: CTSA (中華民國游泳協會)

| Item | Value |
| :--- | :--- |
| Organization | Chinese Taipei Swimming Association (中華民國游泳協會) |
| Base URL | `https://ctsa.utk.com.tw` |
| Access method | HTML pages (ASP.NET Web Forms, GET and POST with `__VIEWSTATE`) |
| CLI group | `oc ctsa` (subcommands `ls`, `get`, `program`, `record`, `team`) |
| Code | `crawler/ctsa_api.py`, `crawler/ctsa.py`, `crawler/ctsa_report_page.py`, `crawler/ctsa_team_api.py`, `crawler/ctsa_handbook_api.py`, `cli/ctsa.py` |

## 1. Endpoints

| Purpose | URL |
| :--- | :--- |
| Meet list and event list (default year) | `https://ctsa.utk.com.tw/CTSA/public/race/game_data.aspx` |
| Meet list and event list (one ROC year) | `https://ctsa.utk.com.tw/CTSA_<year>/public/race/game_data.aspx` |
| Score report of one event | `.../public/race/Report_Score.aspx?id=<rsid>` |
| Meet program links (秩序冊) | `https://ctsa.utk.com.tw/CTSA/practice.aspx` |
| Best records (最高紀錄) | `https://ctsa.utk.com.tw/CTSA/public/race/best_record.aspx` |
| Team and athlete inquiry | `https://ctsa.utk.com.tw/CTSA/public/race/default.aspx?Activity_ID=<meet id>` |

## 2. Requirements

### 2.1 URL and HTTP

- **REQ-CTSA-001**: The function `ctsa_game_data_url(year=None)` returns the default `game_data.aspx` URL when `year` is `None` or empty.
- **REQ-CTSA-002**: The function `ctsa_game_data_url(year=<y>)` returns `https://ctsa.utk.com.tw/CTSA_<y>/public/race/game_data.aspx`. The value `<y>` has 1 to 3 digits.
- **REQ-CTSA-003**: The function accepts the prefix `CTSA_` (for example `CTSA_114`). It removes the prefix before it makes the URL.
- **REQ-CTSA-004**: The function raises `ValueError` for a year that is not 1 to 3 digits.
- **REQ-CTSA-005**: The class `CTSAAPIHandler` sends a browser-like `User-Agent`, `Accept`, and `Accept-Language: zh-TW` header. The server can block the default `python-requests` agent.
- **REQ-CTSA-006**: The handler sends a `Referer` header for event list, report and inquiry requests.

### 2.2 Fixture-first fetch order

The handler reads HTML in this order:

1. `fixture_dir/<fixture name>`, if `fixture_dir` is set and the file exists.
2. `cache_dir/<fixture name>`, if `cache_dir` is set and the file exists.
3. The live web site. The handler then writes the HTML to `cache_dir/<fixture name>`.

- **REQ-CTSA-010**: The handler uses the fixture name `game_data_initial.html` for the first meet list page.
- **REQ-CTSA-011**: The handler uses the fixture name `game_data_activity_<meet id>.html` for the event list of one meet.
- **REQ-CTSA-012**: The handler uses the fixture name `report_score_id_<id>.html` for a score report. It uses `report_score_unknown.html` when the URL has no `id` parameter.
- **REQ-CTSA-013**: The handler uses `team_inquiry_<meet id>_initial.html` for the first inquiry page. It uses `team_inquiry_search_p<page>.html` for each result page.
- **REQ-CTSA-014**: The handler uses `practice_initial.html`, `best_record_initial.html`, `best_record_levels.html` and `best_record_search.html` for the program and record pages.
- **REQ-CTSA-015**: The handler does not write the cache for best record search results and team inquiry results. It disables `cache_dir` during these requests.

### 2.3 Meet list

- **REQ-CTSA-020**: The system reads meets from the `<select name="ctl00$ContentPlaceHolder1$DD_Activity_ID">` element.
- **REQ-CTSA-021**: The system ignores options with an empty value, the value `0`, or the text `請選擇`.
- **REQ-CTSA-022**: The method `get_meets()` returns `Meet(id, name)` objects in ascending numeric order of `id`.

### 2.4 Event list (賽程)

- **REQ-CTSA-030**: To get the event list, the handler POSTs the ASP.NET form of `game_data.aspx`. It sets `ctl00$ContentPlaceHolder1$DD_Activity_ID` to the meet ID.
- **REQ-CTSA-031**: The parser reads the table with `id="ctl00_ContentPlaceHolder1_GridView1"`. If this table does not exist, it uses the first table that contains `Report_Score.aspx` or the text `賽程編號`.
- **REQ-CTSA-032**: If no table exists, the parser returns an empty table with the columns `賽程編號`, `開始時間`, `競賽項目`, `賽制`, `成績報告`, `競賽項目url`.
- **REQ-CTSA-033**: The parser renames the column `項目` to `競賽項目` when `競賽項目` does not exist.
- **REQ-CTSA-034**: The parser adds the columns `競賽項目url`, `成績報告` and `rsid`.
- **REQ-CTSA-035**: The parser reads the race schedule ID (`rsid`) from the event link (`default.aspx?rsid=<n>&Activity_ID=<m>`).
- **REQ-CTSA-036**: If a row has no explicit `Report_Score.aspx` link, the parser makes the link `Report_Score.aspx?id=<rsid>`. Thus a report link exists before the results are published.
- **REQ-CTSA-037**: The parser makes absolute URLs from the `賽事系統` link on the page. If this link does not exist, it uses the default `game_data.aspx` URL.

### 2.5 Score report page (成績報告)

The class `CTSAReportScorePage` parses one `Report_Score.aspx` page.

- **REQ-CTSA-040**: The parser raises `ValueError` if the page has fewer than two tables.
- **REQ-CTSA-041**: The parser reads the event number from the text `項次：<n>` in the first table. It raises `ValueError` if this text does not exist.
- **REQ-CTSA-042**: The parser reads the round type (賽制) at the end of the `項目：` text. The known values are `預賽`, `決賽`, `慢組計時決賽`, `快組計時決賽`, `計時決賽`, `準決賽`.
- **REQ-CTSA-043**: The parser splits the remaining text at the first `組`. The first part is the age group (`歲級`). The second part is the event name (`項目`).
- **REQ-CTSA-044**: The parser reads the date from `時間：<date>`. It reads `大會紀錄` (meet record) and `全國紀錄` (national record) from the second row of the first table.
- **REQ-CTSA-045**: The parser renames the result table headers: `組 別`→`組別`, `水 道`→`水道`, `單 位`→`單位名稱`, `姓 名`→`姓名`, `成 績`→`比賽成績`, `名 次`→`名次`, `積 分`→`積分`, `備 註`→`備註`.
- **REQ-CTSA-046**: For `預賽`, `快組計時預賽` and `快組計時決賽`, the parser maps the header `晉 級` (qualification) to `積分`.
- **REQ-CTSA-047**: The parser fills empty `比賽成績`, `名次` and `備註` with `""`. It fills empty `積分` with `0`.
- **REQ-CTSA-048**: The result table has the columns `組別`, `水道`, `單位名稱`, `姓名`, `比賽成績`, `名次`, `積分`, `備註`, `項次`, `歲級`, `項目`, `賽制`, in this order.
- **REQ-CTSA-049**: The method `to_csv()` writes with `index=False` and `encoding="utf-8-sig"` by default.
- **REQ-CTSA-050**: The CTSA parser does not normalize `比賽成績`. The value stays in the source format (for example `1:05.23`).

### 2.6 Origin workflow (`oc ctsa get --meet`)

- **REQ-CTSA-060**: The function `download_meet_to_origin()` writes one folder for each event that has a report link. The path is `<origin dir>/<meet name>_<meet id>/<age group>/<event name>_<event id>/`.
- **REQ-CTSA-061**: Each event folder contains `report.html`, `metadata.json` and `results.csv`.
- **REQ-CTSA-062**: `metadata.json` contains the fields of `EventMetadata` plus `url`, `meet_id` and `meet_name`.
- **REQ-CTSA-063**: The function uses `Unknown` as the folder name when the age group is empty. It uses `Event_<id>` when the event name is empty.
- **REQ-CTSA-064**: With `event_id`, the function downloads only the event with that `賽程編號`.
- **REQ-CTSA-065**: The function prints an error for a failed event and continues with the next event.
- **REQ-CTSA-066**: The function `combine_from_origin()` reads each folder that contains both `metadata.json` and `results.csv`. It converts each table to the standard schema and joins all tables.

### 2.7 Standard schema conversion

- **REQ-CTSA-070**: The function `ctsa_results_to_standard_schema()` delegates to `standardize_result_df()` and returns the nine standard columns: `名次`, `歲級`, `項目`, `姓名`, `單位名稱`, `比賽成績`, `備註`, `賽事`, `賽制`.
- **REQ-CTSA-071**: The function sets `賽事` to the meet name, adds `""` for missing columns, and normalizes `比賽成績` to `HH:MM:SS.ss`.
- **REQ-CTSA-072**: The function replaces empty values with `""` and converts all values to strings.

### 2.8 Program links (`oc ctsa program`)

- **REQ-CTSA-080**: Without a meet ID, the command lists the meets of `practice.aspx`.
- **REQ-CTSA-081**: With a meet ID, the command POSTs the form one time for each of four buttons: `職員選手名冊`, `分項編配表`, `賽程表`, `人數項目統計表`.
- **REQ-CTSA-082**: The command reads the URL from the `window.open('<url>'` text in each response. It makes the URL absolute.
- **REQ-CTSA-083**: The command writes `<meet name>_program.txt`. Each line has the format `<button name>: <url>`.
- **REQ-CTSA-084**: The program button POSTs go directly to the session. They do not use the fixture or cache folders.

### 2.9 Best records (`oc ctsa record`)

- **REQ-CTSA-090**: The command reads the activity list from `best_record.aspx`.
- **REQ-CTSA-091**: The `--meet` value selects an activity by exact ID. If no ID matches, the command selects all activities whose name contains the value (case-insensitive).
- **REQ-CTSA-092**: For each activity, the handler POSTs an `__EVENTTARGET` change. It reads levels from the first `<select>` whose name contains `DD_Race`.
- **REQ-CTSA-093**: If the activity has no levels, the command uses one level with the name `全國`.
- **REQ-CTSA-094**: If the page has the gender list `ctl00$ContentPlaceHolder1$DropDownList1`, the command queries `1` (`男`) and `2` (`女`). It adds `(男)` or `(女)` to the `級別` value.
- **REQ-CTSA-095**: The record table has the columns `級別`, `項目`, `記錄`, `姓名`, `單位名稱`, `日期`, `賽事`.
- **REQ-CTSA-096**: The parser removes all text up to and including `游泳` (and spaces after it) from `項目`.
- **REQ-CTSA-097**: The command writes one CSV file for each activity: `<activity name>.csv`.

### 2.10 Team and athlete inquiry (`oc ctsa team`)

- **REQ-CTSA-100**: Without `--meet`, the command lists the meets.
- **REQ-CTSA-101**: The `--meet` value selects a meet by exact ID. Else the command selects the first meet whose name contains the value.
- **REQ-CTSA-102**: The `--team` value selects the first option of `ctl00$ContentPlaceHolder1$DD_Parent_Unit_Name` that is equal to the value or contains it. The option `請選擇` is ignored.
- **REQ-CTSA-103**: The `--name` value goes into `ctl00$ContentPlaceHolder1$TB_Search_Str`.
- **REQ-CTSA-104**: The handler reads all result pages. It follows `__doPostBack(..., 'Page$<n+1>')` links and stops when no next link exists or at `--max-pages`.
- **REQ-CTSA-105**: The parser reads the table `ctl00_ContentPlaceHolder1_GV_Race` (or `GridView1`). It removes the last row when the table has a pager row.
- **REQ-CTSA-106**: The parser renames `單位` to `單位名稱`. It copies `參賽者` to `姓名`. It splits `項目名稱` into `歲級` and `項目` at `游泳`.
- **REQ-CTSA-107**: The command writes `<meet name>[_<team>][_<name>].csv`.

### 2.11 Team report and handbook handlers

- **REQ-CTSA-110**: The class `CTSATeamReportAPIHandler` uses the fixture name `team_report_activity_<id>_team_<id>_date_<digits>_page_<n>.html`.
- **REQ-CTSA-111**: The class `CTSAHandbookAPIHandler` uses the fixture name `handbook_<sha1 of URL, first 12 chars>_page_<n>.html`.

See [20-utilities.md](20-utilities.md) for the scripts that use these handlers.

## 3. Output

| Command | Output file | Format |
| :--- | :--- | :--- |
| `oc ctsa ls --meet <id>` | `<output dir>/<meet name>.html.csv` | TSV (tab separator) |
| `oc ctsa ls --meet <id> --write-html` | `<output dir>/<meet name>.html` | HTML |
| `oc ctsa ls --meet <id> --score-page-link` | `<origin dir>/<meet name>_<id>/score_links.csv` | CSV: `賽程編號,開始時間,競賽項目,賽制,rsid,score_page_link` |
| `oc ctsa get --meet <id>` | `<output dir>/<meet name>.csv` | Standard schema (9 columns) |
| `oc ctsa get --input-file <tsv>` | `<name>.raw.csv` and `<name>.csv` | Raw table and standard schema |
| `oc ctsa program <id>` | `<meet name>_program.txt` | Text |
| `oc ctsa record` | `<activity name>.csv` | Record schema |
| `oc ctsa team --meet <id>` | `<meet name>[_<team>][_<name>].csv` | Source columns |

The system replaces the characters `\ / : * ? " < > |` in file names with `_`.

## 4. Known limits

- **Known issue**: `oc ctsa get` accepts `--save-html` and `--html`. The command does not use these options.
- **Known issue**: The team inquiry URL and the program URL always use the `/CTSA/` path. They ignore `--year`.
- **Known issue**: With `--fixture-dir`, every best record query reads the same file `best_record_search.html`. Every level and gender then gives the same table.
- **Known issue**: `results.csv` is written with `utf-8-sig` (BOM). `combine_from_origin()` reads it with `utf-8`. The first column name then starts with `\ufeff` (`組別`). This column is not in the standard schema, so the output is not changed.
- **Known issue**: `combine_from_origin()` walks the folders with `os.walk()`. It does not sort the folders. The row order can change between file systems.
- **Known issue**: The class `EventMetadata` declares the field `age_level` two times.
- **Known issue**: `CTSAAPIHandler` gives `cache_dir` also to `SessionAPIHandler`. A GET can then write a second cache file with a URL-based name.
- `CTSAReportScorePage.get_dataframe()` keeps raw report times (REQ-CTSA-050); `ctsa_results_to_standard_schema()` normalizes times to `HH:MM:SS.ss`.

## 5. Related tests

| Test file | Subject |
| :--- | :--- |
| `test/test_ctsa_report_page.py` | `CTSAReportScorePage` parser |
| `test/test_ctsa_report_score_simple_test.py` | Report page parse of a sample file |
| `test/test_ctsa_fixture_first_crawler.py` | Fixture-first meet list and event list |
| `test/test_ctsa_team_report_fixture_first.py` | Team report handler with fixtures |
| `test/crawler/test_ctsa_team_inquiry_parsers.py` | Team inquiry form and table parsers |

Fixtures: `test/fixtures/ctsa/`, `test/fixtures/ctsa_team/`, `test/samples/ctsa-report-score-id-2870.*`.
