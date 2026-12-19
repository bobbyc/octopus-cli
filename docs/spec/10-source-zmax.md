# Source: ZMAX (Google Drive PDFs)

| Item | Value |
| :--- | :--- |
| Source | Public Google Drive folder containing ZMAX result PDFs |
| Default folder ID | `1XgCEC46mqTEXf9sU0h4L-H_erh7A6c7U` |
| Folder URL | `https://drive.google.com/drive/folders/<folder_id>` |
| Download URL | `https://drive.google.com/uc?export=download&id=<file_id>` |
| CLI group | `oc zmax` (subcommands `ls`, `get`, `extract`) |
| Code | `crawler/zmax.py`, `tool/zmax_pdf_converter.py`, `cli/zmax.py` |

## 1. Requirements

### 1.1 Drive crawler (`ZmaxDriveCrawler`)

- **REQ-ZMAX-001**: `ZmaxDriveCrawler` uses `--folder-id` (or env `ZMAX_FOLDER_ID`), defaulting to `1XgCEC46mqTEXf9sU0h4L-H_erh7A6c7U`.
- **REQ-ZMAX-002**: `fetch_file_list()` unescapes `&quot;`, `\u0026quot;` and `\"` in the folder HTML, matches `([a-zA-Z0-9_-]{25,})` file IDs paired with `.pdf` filenames, and deduplicates by `id`.
- **REQ-ZMAX-003**: `download_file(file_id, output_path)` streams the file from `uc?export=download&id=<file_id>` in 8192-byte chunks.

### 1.2 PDF converter (`ZmaxPdfConverter`)

- **REQ-ZMAX-010**: `ZmaxPdfConverter.extract()` reads all tables across all pages with `pdfplumber`, stripping whitespace and replacing newlines inside cells with `" "`.
- **REQ-ZMAX-011**: The converter skips championship title rows (`"錦標賽"`), event number markers starting with `"NO."` or `"N0."`, and short merged event header rows (`"歲"` and `"公尺"` with `<= 4` non-empty cells and non-status rank).
- **REQ-ZMAX-012**: The converter finds the first row containing `"名次"` and `"姓名"` as the header row, skips repeated header rows and rows with fewer than 5 columns.
- **REQ-ZMAX-013**: When `備註` equals `成績`, the converter clears `備註` to `""`.
- **REQ-ZMAX-014**: The converter renames `單位`→`單位名稱`, `組別`→`歲級`, `競賽項目`→`項目`, `成績`→`比賽成績`, replaces full-width spaces in `姓名`, and normalizes `比賽成績` via `df_standardize_time_record()`.
- **REQ-ZMAX-015**: `extract()` delegates to `standardize_result_df()` and returns all nine standard columns (`名次`, `歲級`, `項目`, `姓名`, `單位名稱`, `比賽成績`, `備註`, `賽事`, `賽制`). `to_csv()` writes UTF-8 CSV without index.

### 1.3 CLI

- **REQ-ZMAX-020**: `oc zmax ls` displays `Index`, `Name`, `ID` for `.pdf` files in the folder.
- **REQ-ZMAX-021**: `oc zmax get` downloads a file by ID or exact name, or downloads all files with `--all`.
- **REQ-ZMAX-022**: `oc zmax extract` converts a local PDF path, downloads and converts `--index <n>`, or downloads and converts all PDFs with `--all`.

## 2. Known limits

- Source PDFs do not provide `賽事` or `賽制`, so both default to `""`.
- Folder HTML scraping relies on Google Drive's inline JSON layout and is marked brittle in code.
- There are no offline unit tests or fixtures for `zmax` in `test/` yet.
