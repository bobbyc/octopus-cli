# Data Model and Time Normalization

## 1. Standard CSV schemas

### 1.1 Competition results schema

The full standard result schema has nine columns in this order:

`名次, 歲級, 項目, 姓名, 單位名稱, 比賽成績, 備註, 賽事, 賽制`

| Column | English meaning | Description |
| :--- | :--- | :--- |
| `名次` | Rank | Final position (for example `1`, `2`) or status text. |
| `歲級` | Age group | Age division or gender group (for example `11 & 12歲級女子組`). |
| `項目` | Event name | Distance and stroke (for example `50公尺自由式`). |
| `姓名` | Swimmer name | Swimmer name, or team member list for relays. |
| `單位名稱` | Team / school | School, club or team name. |
| `比賽成績` | Result time | Normalized swim time (`HH:MM:SS.ss`) or empty string. |
| `備註` | Remarks | Record notes or status (for example `破大會`, `DQ`, `逾時`). |
| `賽事` | Meet name | Competition name. |
| `賽制` | Match type | Round type (`預賽`, `決賽`, `計時決賽`). |

- **REQ-DATA-001**: Result exports use `tool/schema.py` (`STANDARD_RESULT_COLUMNS`, `standardize_result_df()`) to output the nine standard columns in exact order: `名次`, `歲級`, `項目`, `姓名`, `單位名稱`, `比賽成績`, `備註`, `賽事`, `賽制`.
- **REQ-DATA-002**: `standardize_result_df()` maps common column aliases (`選手`/`運動員`/`參賽者`→`姓名`, `單位`/`泳隊名稱`→`單位名稱`, `成績`/`決賽成績`→`比賽成績`, `賽別`→`賽制`, `註記`→`備註`, `競賽項目`→`項目`, `組別`→`歲級` when `歲級` is absent), fills missing columns with `""`, and normalizes `比賽成績` to `HH:MM:SS.ss`.
- **REQ-DATA-002A**: `df_merge_from_csv()` in `tool/dataframe.py` reads input CSVs with `encoding="utf-8-sig"` so both UTF-8 and BOM-prefixed files merge cleanly.

### 1.2 Heat sheet schema (分組表)

Heat sheet parsers (`TpesaHeatsheetConverter`, `LionHeatsheetConverter`) output eleven columns:

`項次, 歲級, 項目, 組次, 組數, 水道, 姓名, 單位名稱, 報名成績, 比賽成績, 備註`

- **REQ-DATA-003**: Heat sheet CSV files include `項次` (event number), `組次` (heat number), `組數` (total heats), `水道` (lane) and `報名成績` (seed time).
- **REQ-DATA-004**: `oc tpds heats` outputs four columns: `項次`, `水道`, `姓名`, `單位名稱`.

## 2. Time format normalization

Code: `src/octopus_cli/crawler/time.py`.

### 2.1 `convert_time_string(time_str)`

- **REQ-TIME-001**: `convert_time_string()` converts `NaN` or `None` to `""`. It converts non-string inputs with `str()` and strips whitespace.
- **REQ-TIME-002**: For `MM:SS.sss` (`^\d{1,2}:\d{2}\.\d{1,3}$`), the function parses `%M:%S.%f` and returns `HH:MM:SS.ss`.
- **REQ-TIME-003**: If seconds overflow (`>= 60`, for example `06:65.17`), the function rolls excess seconds into minutes and hours and formats `HH:MM:SS.ss`.
- **REQ-TIME-004**: For `SS.ss` (`^\d{1,2}\.\d{1,2}$`), the function parses `%S.%f` and returns `00:00:SS.ss`.
- **REQ-TIME-005**: For Chinese strings `<m>分<s>秒<cs>` (for example `1分10秒50`), the function returns `HH:MM:SS.ss` (for example `00:01:10.50`).
- **REQ-TIME-006**: For Chinese strings `<s>秒<cs>` (for example `52秒00`), the function returns `00:00:SS.ss`.
- **REQ-TIME-007**: Strings that do not match any pattern (for example `DQ`, `---`, `""`) return unchanged after strip.

### 2.2 Other time and year helpers

- **REQ-TIME-010**: `df_standardize_time_record(df, column_name="record")` applies `convert_time_string()` to `df[column_name]` in place and returns `df`.
- **REQ-TIME-011**: `convert_time_format(time_str)` extracts the first `[:\d]+\.[\d]+` match and pads missing hours/minutes with `"00"`.
- **REQ-TIME-012**: `convert_to_minutes_format(time_str)` converts `"HH:MM:SS.ss"` to `"MM:SS.ss"` and leaves `"---"` or `NaN` unchanged.
- **REQ-TIME-013**: `ad_to_roc_year(ad_year)` returns `ad_year - 1911`. `roc_to_ad_year(roc_year)` returns `roc_year + 1911`. `get_current_roc_year()` returns the current ROC year.

## 3. Typed dataclasses

| Module | Dataclasses |
| :--- | :--- |
| `crawler/ctsa_api.py` | `Meet`, `Event` |
| `crawler/kcsat.py` | `Competition`, `Level`, `Event`, `Query`, `ResultRow` |
| `crawler/kmaf.py` | `Competition`, `Level`, `Event`, `Query`, `ResultRow` |
| `crawler/tsa.py` | `Competition`, `Event`, `ResultRow` |
| `crawler/ntcs.py` | `NTCSEvent`, `NTCSResultRow` |
| `crawler/tycs.py` | `TycsEvent`, `TycsGroup` |
| `crawler/xports.py` | `XportsResult` |
| `crawler/tp_sport_api.py` | `Race`, `Competition`, `Event` |
| `config/` | `BaseConfig`, `MergeSettings`, `MergeConfig`, `TournamentInfo`, `PersonalBestSettings`, `TeamReportSettings`, `PersonalRecordsConfig` |
