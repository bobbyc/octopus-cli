# Source: TP (臺北市 DSport, ESport and TP Sport)

This file covers three Taipei City data sources. They have different technology.

| Source | Name | Base URL | Access method | CLI group |
| :--- | :--- | :--- | :--- | :--- |
| DSport | 範例121國小分區運動會 (district elementary school games) | `https://dsport.tp.edu.tw/api` | JSON API (GET) | `oc tpds` |
| ESport | 範例121國小運動會 (city elementary school games, finals) | `https://esport.tp.edu.tw/api` | JSON API (GET) | `oc tpes` |
| TP Sport | 臺北市中等學校運動會 and other city games | `https://sport-tp.utk.com.tw` | HTML pages (ASP.NET Web Forms) | `oc tps` |

Code: `crawler/tp.py` (DSport, ESport), `crawler/tp_sport_api.py`, `crawler/tp_sport_report_score_page.py`, `crawler/tp_sport_report_sign_page.py`, `crawler/tp_sport.py` (TP Sport), `cli/tpds.py`, `cli/tpes.py`, `cli/tps.py`.

---

## Part A: DSport and ESport (JSON API)

### A.1 Endpoints

`<base>` is `https://dsport.tp.edu.tw/api` (DSport) or `https://esport.tp.edu.tw/api` (ESport). DSport adds `AreaId=<area>` to each request. ESport has no area.

| Purpose | DSport path | ESport path | Fixture name |
| :--- | :--- | :--- | :--- |
| Schedule (events with `TmId`, `Item`) | `cttime/CtimeList?AreaId=<a>&SkId=sw&GroupId=` | `cttime/CtimeList?SkId=sw` | `ctimelist_area_<a>.json` / `ctimelist.json` |
| Item list (`Item` → `ItemId`) | `aditem/ScpostList?AreaId=<a>&SkId=sw&GroupId=` | `aditem/ScpostList?SkId=sw` | `scpostlist_area_<a>.json` / `scpostlist.json` |
| Ranking of one event | `swscore/ScoreView?AreaId=<a>&TmId=<g>&ItemId=<i>&Ctype=LC&Sort=Rank` | `swscore/ScoreView?TmId=<g>&ItemId=<i>&Ctype=LC&Sort=Rank` | `scoreview_[area_<a>_]tm_<g>_item_<i>.json` |
| History (top 8 of a past year) | `swscorebk/SctableList?Acyear=<y>&AreaId=<a>&TmId=<g>` | `swscorebk/SctableList?Acyear=<y>&TmId=<g>` | `sctablelist_year_<y>_[area_<a>_]tm_<g>.json` |
| Heat list of one event (DSport only) | `swscore/ScoreList?AreaId=<a>&TmId=<g>&ItemId=<i>&Sort=TmNo` | — | `scorelist_area_<a>_tm_<g>_item_<i>.json` |
| Heat sheet published? (DSport only) | `admain/CheckOpdv/<a>` | — | `checkopdv_area_<a>.json` |
| Heats of one school (DSport only) | `swteam/SwteamQuery?AreaId=<a>&keyword=<school>` | — | `swteamquery_area_<a>.json` |

### A.2 Code tables

| Code | Value | Meaning |
| :--- | :--- | :--- |
| Area `1` | `東區` | East district |
| Area `2` | `西區` | West district |
| Area `3` | `南區` | South district |
| Area `4` | `北區` | North district |
| `TmId` `M` | `男子組` | Boys division |
| `TmId` `F` | `女子組` | Girls division |
| `TmId` `X` | `男女混合組` | Mixed division |

### A.3 Requirements

- **REQ-TPDS-001**: The handler reads a fixture file from `fixture_dir` first. If the file does not exist, it gets the JSON from the API.
- **REQ-TPDS-002**: The handler does not write fixture files. With `cache_dir`, `SessionAPIHandler` caches each JSON response with a file name made from the URL.
- **REQ-TPDS-003**: `SessionAPIHandler.fetch_json()` returns `{"result": False}` when the response is empty or is not JSON.
- **REQ-TPDS-004**: The competition name for DSport is `<year>北市小<area name>` (for example `<year>北市小東區`). The competition ID is `<year>-<area>`.
- **REQ-TPES-001**: The competition name for ESport is `<year>北市小`. The competition ID is `<year>`.
- **REQ-TPDS-005**: The method `get_events()` joins the schedule and the item list on `Item`. It drops an event when the item has no `ItemId`.
- **REQ-TPDS-006**: The method `get_levels()` returns one level for each distinct `TmId` in event order. The level name comes from the `TmId` table.
- **REQ-TPDS-007**: The function `tp_convert_scoreview_to_dataframe()` maps `Abbname`→`單位名稱`, `Name`→`姓名`, `Score`→`比賽成績`, `dRank`→`分組名次`, `Rank`→`名次`, `Remark`→`備註`.
- **REQ-TPDS-008**: The function `tp_convert_scoreview_to_dataframe()` replaces `<br/>` in `Name` with a single space and collapses extra whitespace. For relays, teammate names stay separated by spaces. It returns an empty `DataFrame` when `json_data` is empty or is not a list.
- **REQ-TPDS-009**: The function normalizes `比賽成績` with `convert_time_string()` (see [02-data-model.md](02-data-model.md)).
- **REQ-TPDS-010**: The method `get_events()` caches event tables in memory (`self._events_cache`) per instance and validates required columns before indexing. The method `get_results()` sets `歲級` from the `TmId` table and `項目` from the event name. It sets `賽事` to the competition name.
- **REQ-TPDS-011**: The function `tp_convert_to_standard_schema()` drops rows where both `姓名` and `單位名稱` are empty.
- **REQ-TPDS-012**: The DSport and ESport result schema uses the unified nine columns (`名次`, `歲級`, `項目`, `姓名`, `單位名稱`, `比賽成績`, `備註`, `賽事`, `賽制`), defaulting `賽制` to `"決賽"`.
- **REQ-TPDS-013**: The handler applies a polite delay (`request_delay`, default `0.15` seconds) before live network requests. It skips this delay when it reads from fixtures or the file cache.
- **REQ-TPDS-014**: The `oc tpds` commands validate `--area` against `"1"`-`"4"` or `"all"` and exit with code `1` on invalid values. The `oc tpds ls` and `oc tpes ls` commands list the available events. All `oc tpds` and `oc tpes` commands accept `--fixture-dir` and default `--year` to the current ROC year when omitted.

#### History (top 8)

- **REQ-TPDS-020**: The history response is a list of `{"Item": <event>, "lisRank": [<8 strings>]}`.
- **REQ-TPDS-021**: The function `tp_convert_json_to_dataframe()` iterates `lisRank[:8]` safely. It creates one row per non-empty rank slot (or when fewer than 8 entries exist) and sets `名次` from `1` up to `8`.
- **REQ-TPDS-022**: The function `tp_parse_rank_string()` splits a rank string `<name><br/>(<school>)<br/><time>`. It removes tab characters. It replaces `<br/>` between relay names with a space.
- **REQ-TPDS-023**: The function converts the time with `convert_time_format()`.
- **REQ-TPDS-024**: The history command queries `HISTORY_GENDERS` (`"M"`, `"F"`, and `"X"`).

#### Heats (DSport only)

- **REQ-TPDS-030**: The command `oc tpds heats` first calls `CheckOpdv`. If the result is not `true`, the command prints a message and skips the area.
- **REQ-TPDS-031**: Without `--school`, the handler calls `ScoreList` for each event. With `--school`, the handler calls `SwteamQuery` one time.
- **REQ-TPDS-032**: The heat table has the columns `日期`, `開賽時間`, `歲級`, `項目`, `組別`, `水道`, `姓名`, `單位名稱`, `賽事`.
- **REQ-TPDS-033**: The handler maps `TmNo`→`組別` (heat) and `RdNo`→`水道` (lane). It gets `日期` (first 10 characters of `Scdate`) and `開賽時間` (`Ctime`) from the schedule.
- **REQ-TPDS-034**: The handler sorts the heat table by `日期`, `開賽時間`, `歲級`, `項目`, heat number and lane number.

### A.4 Output

| Command | Output file |
| :--- | :--- |
| `oc tpds get --area <n>` | `<year>北市小<area name>.csv` |
| `oc tpds get --area all` | `<year>北市小分區.csv` |
| `oc tpds history --area <n>` | `<year>北市小<area name>_history.csv` |
| `oc tpds history --area all` | `<year>北市小分區_history.csv` |
| `oc tpds heats --area <n> [--school <s>]` | `<year>北市小<area name>[_<s>]_heats.csv` |
| `oc tpds heats --area all [--school <s>]` | `<year>北市小分區[_<s>]_heats.csv` |
| `oc tpes get` | `<year>北市小.csv` |
| `oc tpes history` | `<year>北市小_history.csv` |

All commands resolve output paths with `safe_output_path()` and write CSV files in UTF-8 with BOM (`utf-8-sig`).

### A.5 Known limits

- **Known issue**: The function `tp_convert_teamview_to_dataframe()` maps `RdNo`→`項次` and `TmNo`→`水道`. The heat table maps `TmNo`→`組別` and `RdNo`→`水道`. The two mappings do not agree.
- Without `--debug`, `oc tpds get` and `oc tpes get` count per-event errors and print a summary warning when failures occur; use `--debug` to print full per-event details.
- The API is anonymous. The handler sends no special headers.

### A.6 Related tests

| Test file | Subject |
| :--- | :--- |
| `test/test_tp_dsport_parser.py` | DSport handler with fixtures |
| `test/test_tp_dsport_teamview_parser.py` | `ScoreList` conversion, heats |
| `test/test_tp_esport_parser.py` | ESport handler with fixtures |
| `test/test_tp_cli_offline.py` | Offline `tpds` and `tpes` CLI, relay spacing, short rank lists, and event cache |

Fixtures: `test/fixtures/tp_dsport/`, `test/fixtures/tp_esport/`.

---

## Part B: TP Sport (HTML)

### B.1 Endpoints

| Purpose | URL |
| :--- | :--- |
| Race list and event list (default) | `https://sport-tp.utk.com.tw/public/race/game_data.aspx` |
| Race list and event list (one ROC year) | `https://sport-tp.utk.com.tw/<year>/public/race/game_data.aspx` |
| Score report | `.../Report_Score.aspx?id=<rsid>` |

### B.2 Requirements

- **REQ-TPS-001**: The function `tpsport_game_data_url(year)` returns the year URL for a 1 to 3 digit year. It raises `ValueError` for other values.
- **REQ-TPS-002**: The class `TPSportAPIHandler` uses the same fixture-first order as CTSA: `fixture_dir`, then `cache_dir`, then the network.
- **REQ-TPS-003**: The handler reads races (競賽種類, for example 田徑 and 游泳) from `<select name="ctl00$ContentPlaceHolder1$DD_Race_07_ID">`. It sorts races by ID as text.
- **REQ-TPS-004**: To get the events of one race, the handler POSTs the form with `DD_Race_07_ID=<id>`, an empty `DD_Game_Date` and `__EVENTTARGET=DD_Race_07_ID`. The site then returns all dates.
- **REQ-TPS-005**: With a game date, the handler does a second POST with `DD_Game_Date=<date>`.
- **REQ-TPS-006**: The fixture names are `game_data_initial.html`, `game_data_race_07_<id>.html`, `game_data_race_07_<id>__date_<date>.html` and `report_score_id_<id>.html`. Non-alphanumeric characters in `<id>` and `<date>` become `_`.
- **REQ-TPS-007**: The event table parser reads `GridView1`. Else it uses the first table that contains `賽程編號` and `成績`.
- **REQ-TPS-008**: The parser adds `競賽項目url`, `檢錄單` (sign-in sheet) and `成績報告` links. A `Report_Score.aspx` link becomes `成績報告`. A link that contains `Sign` becomes `檢錄單`.
- **REQ-TPS-009**: If the links are not found by name, the parser uses the second link as `檢錄單` and the third link as `成績報告`. Then it derives `成績報告` from `rsid`.
- **REQ-TPS-010**: When no `--competition` is given, the commands use race ID `0B` (swimming).

#### Score report page

- **REQ-TPS-020**: The class `TPSportReportScorePage` raises `ValueError` if the page has fewer than two tables.
- **REQ-TPS-021**: The parser reads `場次` (session number) from the first cell. It reads `項目：<age group><event> <type>` from the second cell. The type is `計時決賽`, `預賽` or `決賽`.
- **REQ-TPS-022**: The parser splits age group and event at the first `組`.
- **REQ-TPS-023**: The parser reads the date `時間：<yyy/mm/dd>`, the text `共 n組 n人取 n名`, and `大會紀錄`.
- **REQ-TPS-024**: The parser renames `單 位`→`單位名稱`, `姓 名`→`姓名`, `成 績`→`比賽成績`, `名 次`→`名次`, `備 註`→`備註`. It adds `項次` (from `場次`), `歲級`, `項目` and `賽制`.
- **REQ-TPS-025**: The parser keeps all rows. It fills empty cells with `""`.

#### Standard schema

- **REQ-TPS-030**: The function `tpsport_results_to_standard_schema()` delegates to `standardize_result_df()` and returns the nine standard columns (`名次`, `歲級`, `項目`, `姓名`, `單位名稱`, `比賽成績`, `備註`, `賽事`, `賽制`). When `include_id=True`, it appends `id`.
- **REQ-TPS-031**: If `姓名` starts with 4 digits, the function strips the digits (storing them in `id` when `include_id=True`) and removes full-width spaces (`　`).
- **REQ-TPS-032**: The function normalizes `比賽成績` to `HH:MM:SS.ss` and preserves `賽制`.

#### Sign-in sheet page (檢錄單)

- **REQ-TPS-040**: The class `TPSportReportSignPage` finds each group by `<div id="signtitle">`. It reads the next table as metadata and the next `table#table1` as results.
- **REQ-TPS-041**: The parser renames `檢 錄`→`檢錄`, `水 道`→`水道`, `單 位`→`單位名稱`, `姓 名`→`姓名`, `名 次`→`名次`, `備 註`→`備註`. It adds `場次`, `歲級`, `項目`, `組別` (`<n>/<total>`).
- **REQ-TPS-042**: The parser drops rows where both `單位名稱` and `姓名` are empty.
- No `oc` command uses this class. Only tests use it.

### B.3 Output

| Command | Output file | Format |
| :--- | :--- | :--- |
| `oc tps ls` | `<page title>-<race name>[_date_<date>].html.csv` | TSV |
| `oc tps ls --write-html` | `<page title>-<race name>[_date_<date>].html` | HTML |
| `oc tps get ...` | `<name>.raw.csv` and `<name>.csv` | `utf-8-sig` (BOM) |

The `<name>` value is `--name`, else the race name, else the input file name before the first `.`, else `unknown`.

### B.4 Known limits

- **Known issue**: `oc tps get` without `--all-events`, `--event` or `--input-file` finds no URLs. It prints `No report URLs found to process.`
- **Known issue**: `TPSportReportSignPage._parse_metadata()` prints debug output with `print()`. If the `項目` text does not match, the variable `event_level` is not set and the method raises `UnboundLocalError`.
- **Known issue**: `crawler/tp_sport.py` contains the function `ctsa_parse_html_handbook()`. The name says CTSA, but the function is in the TP Sport module. It returns one DataFrame.
- `oc tps ls --year` and `oc tps get --year` select the year URL. The `--debug` option prints one line only.

### B.5 Related tests

| Test file | Subject |
| :--- | :--- |
| `test/test_tp_sport_api.py` | Handler, event table parser |
| `test/test_tp_sport_report_page.py` | Score page and sign page parsers |
| `test/test_tp_sport_comprehensive.py` | Sign page parser on a sample file |

Fixtures: `test/fixtures/tp_sport/`, `test/samples/tp-sport-report-*.htm*`.
