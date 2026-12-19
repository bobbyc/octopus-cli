# Source: Lion Cup (幼獅盃分齡游泳賽)

| Item | Value |
| :--- | :--- |
| Competition | Lion Cup Age Group Swimming Meet (幼獅盃分齡游泳賽) |
| Access method | Local PDF files (heat sheet 分組表, results 成績). The system does not download these files. |
| CLI group | `oc lion` (subcommands `heatsheet`, `extract`) |
| Code | `tool/pdf_converter.py` (`LionHeatsheetConverter`, `LionPdfConverter`), `crawler/lion.py`, `cli/lion.py` |

## 1. Flow

1. Get the PDF file from the organizer. Do this step manually.
2. Run `oc lion heatsheet <pdf>` for a heat sheet.
3. Run `oc lion extract <pdf>` for a results file or a heat sheet (auto-detect).

## 2. Requirements

### 2.1 Event title pattern

The pattern `LION_HEADER_PATTERN` (and the same pattern in `LionHeatsheetConverter`) reads:

`第 <n> 項 [(…合併…)] <age>歲[以上] <gender/group>組 <distance>公尺 [<stroke>] [第 <heat>/<heats> 組]`

- **REQ-LION-001**: The pattern accepts an optional note in brackets that contains `合併` (merged groups). Both half-width and full-width brackets are accepted.
- **REQ-LION-002**: The age part accepts `<n>歲`, `<n>-<m>歲` and `<n>歲以上`, then Chinese characters or `、`, then `組`.
- **REQ-LION-003**: The stroke part accepts `蝶式`, `仰式`, `蛙式`, `捷式`, `自由式`, `混合式`, `接力`, `混合式接力`, `自由式接力`.
- **REQ-LION-004**: The parser removes all spaces from the age group and the event.
- **REQ-LION-005**: If the event is exactly `100公尺` (no stroke), the parser changes it to `100公尺捷式`.
- **REQ-LION-006**: The function `lion_parse_event_title()` returns `(項次, 歲級, 項目)`. For example, `第1項 7-8歲 女子組 50公尺 蝶式 第1/1組` gives `("1", "7-8歲女子組", "50公尺蝶式")`.
- **REQ-LION-007**: If the main pattern does not match, the function splits the text at the first `<digits>公尺`. It returns `(None, None, None)` if the text has no `第 <n> 項`.

### 2.2 Heat sheet (`oc lion heatsheet`)

- **REQ-LION-010**: `LionHeatsheetConverter` uses the same row rules as `TpesaHeatsheetConverter` (see [10-source-tpesa.md](10-source-tpesa.md), REQ-TPESA-034 to REQ-TPESA-036).
- **REQ-LION-011**: If the title pattern does not match, the converter reads only the event number, heat and heat count. It keeps the last age group and event.
- **REQ-LION-012**: The output columns are `項次`, `歲級`, `項目`, `組次`, `組數`, `水道`, `姓名`, `單位名稱`, `報名成績`, `比賽成績`, `備註`.
- **REQ-LION-013**: The converter keeps lane remarks in `備註` as they are in the PDF.

### 2.3 Results (`oc lion extract`)

- **REQ-LION-020**: `LionPdfConverter` reads the text of page 1. If the text contains `報名成績` or `水道`, and does not contain `名次`, the converter uses `LionHeatsheetConverter`.
- **REQ-LION-021**: Else the converter uses the TPESA results logic (REQ-TPESA-021 to REQ-TPESA-025).

### 2.4 Intermediate CSV conversion

- **REQ-LION-030**: The function `lion_convert_tour_data(csv)` splits a CSV text at lines that start with `第 <n> 項`.
- **REQ-LION-031**: The function drops rows with an empty `姓名` when the table has `水道` and `姓名` columns.
- **REQ-LION-032**: The function adds `項次` (integer when numeric), `歲級` and `項目`. It normalizes `比賽成績` when the column exists.
- **REQ-LION-033**: The function returns an empty DataFrame when the text has no title line. No `oc` command uses this function.

## 3. Output

| Command | Output |
| :--- | :--- |
| `oc lion heatsheet <pdf> [-o <csv>]` | Heat sheet CSV, UTF-8. Default: PDF path with suffix `.csv`. |
| `oc lion extract <pdf> [-o <csv>]` | Heat sheet CSV or results CSV, UTF-8. Default: PDF path with suffix `.csv`. |

The command exits with code 1 when the PDF does not exist or the conversion fails.

## 4. Known limits

- The parser does not change `捷式` to `自由式`. Both names can occur in the output.
- The results path has the same limits as the TPESA results converter (no event columns, no time normalization).
- The heat sheet pattern is copied in two places (`crawler/lion.py` and `tool/pdf_converter.py`).

## 5. Related tests

| Test file | Subject |
| :--- | :--- |
| `test/test_lion_parser.py` | `lion_parse_event_title()`, full heat sheet PDF, auto-detect |

> [!WARNING]
> `test/test_lion_parser.py` reads a PDF file from an absolute local path outside the repository. Only the title parser test runs on other computers.
