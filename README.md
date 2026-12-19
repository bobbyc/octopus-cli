# octopus-cli (`oc`)

[English](#english) | [繁體中文](#繁體中文)

A command-line tool (`oc`) for crawling public Taiwanese swimming competition results from websites and PDF files into standardized CSV files.

> [!IMPORTANT]
> - **Not affiliated:** This project is not affiliated with, endorsed by, or connected to any swimming association or government agency listed below.
> - **No data guarantee:** Data is extracted from public pages. Always verify critical records against official announcements.
> - **No maintenance guarantee:** Released under the [MIT License](LICENSE) as-is, without any guarantee of ongoing support or fixes.
> - **CLI only:** Built with Typer and Rich terminal formatting (there is no full-screen TUI).

---

## English

### Requirements

- **Python 3.10 or newer**
- Recommended: [`uv`](https://docs.astral.sh/uv/) (or standard `python -m venv` + `pip`)
- Optional: `wkhtmltopdf` (only needed for `ctsa_personal_report.py` HTML-to-PDF rendering)

### Installation

#### Option 1: Using `uv` (Recommended)

```bash
git clone https://github.com/bobbyc/octopus-cli.git
cd octopus-cli
uv sync
uv run oc --help
```

#### Option 2: Using `venv` and `pip`

```bash
git clone https://github.com/bobbyc/octopus-cli.git
cd octopus-cli
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
oc --help
```

### Quick Usage

```bash
# 1. List meets from a supported site (e.g. KCSAT Kaohsiung or CTSA)
oc kcsat ls
oc ctsa ls --year 114

# 2. Drill down into levels/events before downloading
oc kcsat ls --meet 9
oc ctsa ls --meet 169

# 3. Download results to standardized CSV
oc kcsat get --meet 9 --output-dir ./output
oc ctsa get --meet 169 --output-dir ./output

# 4. Use --cache-dir when iterating to avoid repeated requests
oc ctsa get --meet 169 --cache-dir ./cache --output-dir ./output

# 5. Parse local PDF result sheets or heat sheets (分組表)
oc tpesa extract result.pdf -o result.csv
oc tpesa heatsheet heats.pdf -o heats.csv
oc lion heatsheet lion_heats.pdf -o lion_heats.csv
```

Run `oc <command> --help` (for example `oc tpds --help`) to inspect all options.

### Supported Sources

| Command | Source | Input Type |
| :--- | :--- | :--- |
| `oc ctsa` | CTSA (中華民國游泳協會) | HTML reports |
| `oc tps` | TP Sport (臺北市政府體育局) | HTML reports |
| `oc tpds`, `oc tpes` | TP school sports (DSport, ESport) | JSON API |
| `oc tpesa` | TPESA (臺北市體育總會游泳協會) | PDF |
| `oc kcsat`, `oc das`, `oc tcmss`, `oc khmss`, `oc tcsa` | KCSAT family (`swim*` aliases: `swim4`–`swim8`) | JSON + HTML |
| `oc kmaf` | KMAF (高雄市體育總會) | HTML |
| `oc tsa` | TSA (臺南市游泳委員會) | HTML |
| `oc ntcs` | NTCS (新北市體育總會) | HTML |
| `oc tycs` | TYCS (桃園市體育總會) | HTML |
| `oc xports` | XPORTS | Public Google Sheet (`--spreadsheet-id`) |
| `oc zmax` | ZMAX | Shared Drive PDFs |
| `oc lion` | Lion Cup (幼獅盃) | Local PDF |

### Output CSV Format

Standard result columns:

`名次, 歲級, 項目, 姓名, 單位名稱, 比賽成績, 備註, 賽事, 賽制`

Swim times are normalized to `HH:MM:SS.ss` where supported. See [docs/spec/02-data-model.md](docs/spec/02-data-model.md) for exact schemas per source.

### Configuration Examples

The [examples/](examples/README.md) directory contains sample configs (with fake data) for the CSV merge and personal-record utilities.

### Development & Verification

```bash
uv sync
./scripts/verify.sh    # compileall + privacy/spec guardrails + offline pytest
```

- All tests run strictly offline against fake fixtures (`test/conftest.py` blocks outbound sockets).
- Read [AGENTS.md](AGENTS.md) for coding-agent and repository rules.
- Read [CONTRIBUTING.md](CONTRIBUTING.md) for adding a new crawler.

### Responsible Use & Privacy

- Crawl only public pages; never bypass logins, CAPTCHAs, or rate limits.
- Keep request rates low and reuse `--cache-dir` during development.
- Competition results may include minors' names; do not redistribute scraped data in harmful ways. See [SECURITY.md](SECURITY.md) for vulnerability reporting and data-removal policy.

### Documentation

- [docs/spec/](docs/spec/README.md): As-built specification (ASD-STE100 + zh-TW terminology tables)
- [AGENTS.md](AGENTS.md): Guide for coding agents and contributors

---

## 繁體中文

`octopus-cli`（指令名稱 `oc`）是一個命令列工具，用來從台灣公開的游泳賽事網站與 PDF 秩序冊／成績表擷取資料，並整理成統一欄位的 CSV 檔案。

> [!IMPORTANT]
> - **非官方專案：** 本工具與下方列出的任何游泳協會、運動總會或政府機關皆無隸屬、合作或背書關係。
> - **不保證資料正確性：** 成績皆來自公開網頁或文件，重要成績請務必以官方正式公告為準。
> - **不保證維護：** 本專案採 [MIT 授權](LICENSE) 釋出，不提供維護保證或修復時程承諾。
> - **純命令列介面：** 採用 Typer 與 Rich 終端機表格／進度條輸出，無全螢幕 TUI。

### 系統需求

- **Python 3.10 或以上版本**
- 建議使用 [`uv`](https://docs.astral.sh/uv/)（或 Python 內建 `venv` 與 `pip`）
- 選用：`wkhtmltopdf`（僅執行 `ctsa_personal_report.py` 將 HTML 轉為個人 PDF 報告時需要）

### 安裝步驟

#### 方式一：使用 `uv`（推薦）

```bash
git clone https://github.com/bobbyc/octopus-cli.git
cd octopus-cli
uv sync
uv run oc --help
```

#### 方式二：使用 `venv` 與 `pip`

```bash
git clone https://github.com/bobbyc/octopus-cli.git
cd octopus-cli
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
oc --help
```

### 快速上手

```bash
# 1. 列出網站上的賽事清單（例如高市水上 / 中華泳協）
oc kcsat ls
oc ctsa ls --year 114

# 2. 查看單一賽事的組別或項目清單
oc kcsat ls --meet 9
oc ctsa ls --meet 169

# 3. 下載賽事成績並匯出標準化 CSV
oc kcsat get --meet 9 --output-dir ./output
oc ctsa get --meet 169 --output-dir ./output

# 4. 開發或重複測試時建議加上 --cache-dir，避免重複發送網路請求
oc ctsa get --meet 169 --cache-dir ./cache --output-dir ./output

# 5. 解析本機 PDF 成績表或分組表（會自動偵測格式）
oc tpesa extract result.pdf -o result.csv
oc tpesa heatsheet heats.pdf -o heats.csv
oc lion heatsheet lion_heats.pdf -o lion_heats.csv
```

可使用 `oc <指令群組> --help`（例如 `oc tpds --help`）查看完整參數說明。

### 支援的資料來源

| 指令 | 單位／賽事來源 | 資料格式 |
| :--- | :--- | :--- |
| `oc ctsa` | 中華民國游泳協會（CTSA） | HTML 成績報告 |
| `oc tps` | 臺北市政府體育局（TP Sport） | HTML 成績報告 |
| `oc tpds`、`oc tpes` | 臺北市中小學運動會（DSport / ESport） | JSON API |
| `oc tpesa` | 臺北市體育總會游泳協會（TPESA） | PDF |
| `oc kcsat`、`oc das`、`oc tcmss`、`oc khmss`、`oc tcsa` | KCSAT 系列網站（另支援別名 `swim4`–`swim8`） | JSON + HTML |
| `oc kmaf` | 高雄市體育總會游泳委員會（KMAF） | HTML |
| `oc tsa` | 臺南市游泳委員會（TSA） | HTML |
| `oc ntcs` | 新北市體育總會（NTCS） | HTML |
| `oc tycs` | 桃園市體育總會（TYCS） | HTML |
| `oc xports` | XPORTS | 公開 Google 試算表（需提供 `--spreadsheet-id`） |
| `oc zmax` | ZMAX 運博 | Google 雲端硬碟公開 PDF |
| `oc lion` | 幼獅盃分齡游泳賽 | 本機 PDF |

### 輸出 CSV 格式

標準成績欄位順序為：

`名次, 歲級, 項目, 姓名, 單位名稱, 比賽成績, 備註, 賽事, 賽制`

時間格式會盡可能標準化為 `HH:MM:SS.ss`。各來源實際欄位細節請見 [docs/spec/02-data-model.md](docs/spec/02-data-model.md)。

### 設定檔範例

[examples/](examples/README.md) 目錄提供合併 CSV 與個人成績報告工具的假資料範例設定檔，可複製後自行修改使用。

### 開發與本地驗證

```bash
uv sync
./scripts/verify.sh    # 執行語法檢查、隱私與規格 Guardrail、以及離線 pytest 測試
```

- 所有測試皆為**離線執行**（`test/conftest.py` 會在測試期間封鎖對外網路連線），並僅使用假資料測試檔。
- 開發與 AI Coding Agent 規範請參閱 [AGENTS.md](AGENTS.md)。
- 新增其他網站爬蟲流程請參閱 [CONTRIBUTING.md](CONTRIBUTING.md)。

### 合理使用與資料隱私

- 僅抓取公開網頁資料，嚴禁繞過登入、驗證碼或存取限制。
- 請降低請求頻率，並善用 `--cache-dir` 快取。
- 賽事名單可能包含未成年選手姓名，請勿不當散布擷取資料。漏洞通報與資料移除請求政策請見 [SECURITY.md](SECURITY.md)。

### License / 授權條款

[MIT License](LICENSE). Copyright (c) 2025 Bobby Chien.
