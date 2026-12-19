# Source: TPESA (臺北市體育總會游泳協會)

| Item | Value |
| :--- | :--- |
| Organization | Taipei Swimming Association (臺北市體育總會游泳協會) |
| Index page | `https://tpesa.org.tw/new/` |
| Access method | HTML index page with links to PDF files. The system parses the PDF files locally. |
| CLI group | `oc tpesa` (subcommands `pdf ls`, `pdf get`, `extract`, `heatsheet`, `pdf extract`, `pdf heatsheet`) |
| Code | `crawler/tpesa.py`, `tool/pdf_converter.py` (`TpesaPdfConverter`, `TpesaHeatsheetConverter`), `cli/tpesa.py`, `tpesa_merge_csv.py` |

## 1. Request flow

1. `oc tpesa pdf ls` gets the index page. It lists the PDF links.
2. `oc tpesa pdf get <index or keyword>` downloads one PDF file.
3. `oc tpesa extract <pdf>` converts a results PDF (成績) to CSV.
4. `oc tpesa heatsheet <pdf>` converts a heat sheet PDF (分組表) to CSV.

Steps 3 and 4 do not use the network.

## 2. Requirements

### 2.1 PDF link list

- **REQ-TPESA-001**: The class `TpesaPdfCrawler` sends a browser-like `User-Agent` header. It decodes the index page as UTF-8.
- **REQ-TPESA-002**: The crawler reads each `<button onclick="window.open('<url>')">`. It keeps the link when the button text contains `成績` (results) or `紀錄` (records).
- **REQ-TPESA-003**: The crawler also reads each `<a href>` whose text contains `成績` or `紀錄`. It ignores `#` and `/`.
- **REQ-TPESA-004**: The crawler removes duplicate URLs. It keeps the first link for each URL.
- **REQ-TPESA-005**: `oc tpesa pdf ls` shows a table with the columns `Index`, `Title`, `URL`. The index starts at `0`.

### 2.2 PDF download

- **REQ-TPESA-010**: `oc tpesa pdf get` first reads the argument as an index. If the index is not valid, it selects the first link whose title contains the argument.
- **REQ-TPESA-011**: The command writes `<title>.pdf` into `--output-dir`. It keeps letters, digits, spaces and the characters `- _ . ( )` in the file name.
- **REQ-TPESA-012**: The crawler converts a Google Drive link `.../file/d/<id>/view...` to `https://drive.google.com/uc?export=download&id=<id>`.
- **REQ-TPESA-013**: The crawler downloads in parts of 8192 bytes.

### 2.3 Results PDF (`extract`)

- **REQ-TPESA-020**: The class `TpesaPdfConverter` reads the text of page 1. If the text contains `報名成績` or `水道`, and does not contain `名次`, the converter uses `TpesaHeatsheetConverter`.
- **REQ-TPESA-021**: The converter reads all table rows from all pages with `pdfplumber`. It ignores rows where all cells are empty.
- **REQ-TPESA-022**: The header row is the first row that contains a cell equal to `名次`. If no such row exists, the first row is the header.
- **REQ-TPESA-023**: The converter removes rows where the first cell starts with `第` and contains `項` (event title rows). It removes rows equal to the header.
- **REQ-TPESA-024**: The converter renames `項次` to `項目`. It replaces full-width spaces in `姓名` with normal spaces.
- **REQ-TPESA-025**: The converter prints a warning when `名次`, `姓名`, `單位名稱` or `比賽成績` is missing.
- **REQ-TPESA-026**: The converter writes UTF-8 CSV without index. The default output path is the PDF path with the suffix `.csv`.

### 2.4 Heat sheet PDF (`heatsheet`)

- **REQ-TPESA-030**: The class `TpesaHeatsheetConverter` removes new-line characters inside cells.
- **REQ-TPESA-031**: A row whose first cell starts with `第` and contains `項` is an event title. The converter reads `第 <n> 項 <age group><event> 第 <heat>/<heats> 組`.
- **REQ-TPESA-032**: If the main pattern does not match, the converter splits the title text at the first digit. The text before the digit is the age group. The rest is the event.
- **REQ-TPESA-033**: The converter removes all spaces from the age group and the event.
- **REQ-TPESA-034**: The converter skips a row when the first cell contains `檢錄` or the second cell contains `水道`.
- **REQ-TPESA-035**: A swimmer row has more than 3 cells and a numeric second cell (the lane). The cells are lane, name, team, entry time, result time and remarks.
- **REQ-TPESA-036**: The converter skips a lane when both name and team are empty. It keeps relay rows that have a team and no swimmer name.
- **REQ-TPESA-037**: The output columns are `項次`, `歲級`, `項目`, `組次`, `組數`, `水道`, `姓名`, `單位名稱`, `報名成績`, `比賽成績`, `備註`.

### 2.5 Legacy CSV conversion

- **REQ-TPESA-040**: The function `tpesa_convert_tour_data(csv)` splits an intermediate CSV at title lines `第 <n> 項 <age>[歲|級][男|女]子組<event>`.
- **REQ-TPESA-041**: The function adds `項次`, `歲級` and `項目`. It normalizes `比賽成績` with `convert_time_string()`.
- **REQ-TPESA-042**: For relay events (`項目` contains `接力`), the function copies `備註` to `姓名`.
- **REQ-TPESA-043**: The function returns the columns `名次`, `歲級`, `項目`, `姓名`, `單位名稱`, `比賽成績`, `備註`.
- **REQ-TPESA-044**: If the count of titles and tables is not equal, the function prints the counts and returns an empty list.

See [20-utilities.md](20-utilities.md) for `tpesa_merge_csv.py`.

## 3. Output

| Command | Output |
| :--- | :--- |
| `oc tpesa pdf ls` | Terminal table only |
| `oc tpesa pdf get <x> [--output-dir <d>]` | `<d>/<title>.pdf` |
| `oc tpesa extract <pdf> [-o <csv>]` | Results CSV with the PDF header columns |
| `oc tpesa heatsheet <pdf> [-o <csv>]` | Heat sheet CSV (11 columns) |

## 4. Known limits

- **Known issue**: The results converter removes event title rows. It does not copy the age group and event to the swimmer rows. The results CSV then has no `歲級` and no event name.
- **Known issue**: The results converter renames `項次` (event number) to `項目` (event name). The meaning of the column changes.
- **Known issue**: The results converter does not normalize times.
- **Known issue**: `tpesa_convert_tour_data()` replaces `00:00.00` with `""` after the normalization. The normalized value is `00:00:00.00`, so the replacement never occurs.
- **Known issue**: When `tpesa_convert_tour_data()` returns an empty list, `tpesa_merge_csv.py` fails when it adds the `賽事` column.
- `oc tpesa pdf get` prints an error and exits with code 0 when no link matches.
- The crawler has no cache and no fixture support.

## 5. Related tests

| Test file | Subject |
| :--- | :--- |
| `test/test_tpesa_heatsheet.py` | `TpesaHeatsheetConverter` on a full heat sheet PDF |

> [!WARNING]
> `test/test_tpesa_heatsheet.py` reads a PDF file from an absolute local path outside the repository. The test fails on other computers. See [30-testing.md](30-testing.md).
