# CLI Reference

The root command is `oc`. It uses Typer (`octopus_cli.cli.main:app`).

## 1. Common CLI rules

- **REQ-CLI-001**: `oc --help` shows all top-level commands, command groups and shell completion flags (`--install-completion`, `--show-completion`).
- **REQ-CLI-002**: Every command group exits with code `0` when called with `--help`.
- **REQ-CLI-003**: Source command groups typically provide `ls` to list remote entities and `get` to download results. PDF and special sources provide `extract`, `heatsheet`, `history`, `heats`, `program`, `record` or `team` where needed.
- **REQ-CLI-004**: Commands write CSV files to `--output-dir` (or `--output`), which defaults to the current directory (`.`) unless specified otherwise.

## 2. Root commands

| Command | Purpose |
| :--- | :--- |
| `oc hello` | Print `"Hello from Octopus CLI!"`. |
| `oc help` | Print root command help text. |

## 3. Command groups

### 3.1 `ctsa`

Source: CTSA (`ctsa.utk.com.tw`). Code: `cli/ctsa.py`.

| Subcommand | Key options and arguments | Description |
| :--- | :--- | :--- |
| `oc ctsa ls` | `--meet`, `--year`, `--html`, `--output-dir`/`-o`, `--write-html`/`--save-html`, `--debug/--no-debug`, `--cache-dir`, `--fixture-dir`, `--score-page-link`, `--origin-dir` | List meets, or list events for `--meet`. |
| `oc ctsa get` | `--meet`/`-m`, `--event`/`-e`, `--input-file`, `--output-dir`/`-o`, `--origin-dir`, `--save-html`/`--write-html`, `--html`, `--debug/--no-debug`, `--cache-dir`, `--fixture-dir`, `--year` | Download event reports to `origin/` and combine into CSV. |
| `oc ctsa program` | `[meet_id]`, `--output-dir`/`-o`, `--year`, `--cache-dir` | List meets, or save program resource links to text file. |
| `oc ctsa record` | `--output`/`-o`, `--meet`/`-m`, `--year`, `--cache-dir`, `--fixture-dir` | Get CTSA best records into CSV files. |
| `oc ctsa team` | `--meet`/`-m`, `--team`/`-t`, `--name`/`-n`, `--output-dir`/`-o`, `--max-pages`, `--year`, `--cache-dir`, `--fixture-dir` | Query team or athlete results. |

### 3.2 `tps`

Source: TP Sport (`sport-tp.utk.com.tw`). Code: `cli/tps.py`.

| Subcommand | Key options | Description |
| :--- | :--- | :--- |
| `oc tps ls` | `--year`, `--competition`, `--date`, `--races`, `--all`, `--html`, `--write-html/--no-write-html`, `--output-dir`, `--name`, `--debug/--no-debug`, `--cache-dir`, `--fixture-dir` | List sports, competitions or events. |
| `oc tps get` | `--competition`, `--event`, `--all-events/--no-all-events`, `--input-file`, `--output-dir`, `--name`/`--tournament-name`, `--debug/--no-debug`, `--cache-dir`, `--fixture-dir`, `--year` | Download competition results to CSV. |

### 3.3 KCSAT family (`kcsat`, `das`, `swim4`, `tcmss`, `swim6`, `khmss`, `swim7`, `tcsa`, `swim8`)

Code: `cli/kcsat.py`. Each group supports the group option `--origin` (default `origin`).

| Command group | Alias | Target site |
| :--- | :--- | :--- |
| `oc kcsat` | — | KCSAT Kaohsiung (`swim.kcsat.org`) |
| `oc das` | `oc swim4` | Dream Academy of Sports (`swim4.kcsat.org`) |
| `oc tcmss` | `oc swim6` | Taichung Middle School Sports (`swim6.kcsat.org`) |
| `oc khmss` | `oc swim7` | Kaohsiung Middle School Sports (`swim7.kcsat.org`) |
| `oc tcsa` | `oc swim8` | Taichung Sports Association (`swim8.kcsat.org`) |

| Subcommand | Key options | Description |
| :--- | :--- | :--- |
| `ls` | `--meet`, `--level`, `--cache-dir` | List meets, levels for `--meet`, or events for `--level`. |
| `get` | `--meet`, `--level`, `--event`, `--output-dir` (default `.`), `--cache-dir` | Download results for all meets, one meet, one level or one event. |

### 3.4 `kmaf`

Source: KMAF (`kcc.nowforyou.com`). Code: `cli/kmaf.py`.

| Subcommand | Key options | Description |
| :--- | :--- | :--- |
| `oc kmaf ls` | `--competition`, `--cache-dir` | List competitions, or list levels and events for `--competition`. |
| `oc kmaf get` | `--competition`, `--all`, `--latest` (default `True`), `--output-dir` (default `.`), `--cache-dir` | Download latest, specified or all competitions to CSV. |

### 3.5 `tsa`

Source: TSA (`www.tainanswim.com.tw`). Code: `cli/tsa.py`.

| Subcommand | Key options | Description |
| :--- | :--- | :--- |
| `oc tsa ls` | `--competition`, `--cache-dir` | List competitions, or list events for `--competition`. |
| `oc tsa get` | `--competition`, `--all`, `--latest` (default `True`), `--output-dir` (default `.`), `--cache-dir` | Download latest, specified or all competitions to CSV. |

### 3.6 `tpds`

Source: TP DSport (`dsport.tp.edu.tw`). Code: `cli/tpds.py`.

| Subcommand | Key options | Description |
| :--- | :--- | :--- |
| `oc tpds ls` | `--area` (required), `--year` (default current ROC year), `--cache-dir`, `--fixture-dir` | List events for area `1`-`4` or `all`. |
| `oc tpds get` | `--area` (required), `--year` (default current ROC year), `--output-dir` (default `.`), `--cache-dir`, `--fixture-dir`, `--debug/--no-debug` | Fetch current ScoreView results for area `1`-`4` or `all`. |
| `oc tpds history` | `--year` (required), `--area` (required), `--output-dir` (default `.`), `--cache-dir`, `--fixture-dir` | Fetch Top-8 historical archive results. |
| `oc tpds heats` | `--area` (required), `--year` (default current ROC year), `--school`, `--output-dir` (default `.`), `--cache-dir`, `--fixture-dir` | Fetch heat and lane assignments (`dvview` API). |

### 3.7 `tpes`

Source: TP ESport (`esport.tp.edu.tw`). Code: `cli/tpes.py`.

| Subcommand | Key options | Description |
| :--- | :--- | :--- |
| `oc tpes ls` | `--year` (default current ROC year), `--cache-dir`, `--fixture-dir` | List events for the competition year. |
| `oc tpes get` | `--year` (default current ROC year), `--output-dir` (default `.`), `--cache-dir`, `--fixture-dir`, `--debug/--no-debug` | Fetch current ScoreView results. |
| `oc tpes history` | `--year` (required), `--output-dir` (default `.`), `--cache-dir`, `--fixture-dir` | Fetch Top-8 historical archive results. |

### 3.8 `tpesa`

Source: TPESA (`www.tpesa.org.tw`, PDF files). Code: `cli/tpesa.py`.

| Subcommand | Key arguments and options | Description |
| :--- | :--- | :--- |
| `oc tpesa extract` | `{pdf_path}` (required), `--output`/`-o` | Extract result PDF (or auto-detected heat sheet) to CSV. |
| `oc tpesa heatsheet` | `{pdf_path}` (required), `--output`/`-o` | Parse heat sheet PDF into CSV. |
| `oc tpesa pdf ls` | — | List available PDFs from TPESA web site. |
| `oc tpesa pdf get` | `{keyword_or_index}` (required), `--output-dir` (default `.`) | Download a PDF by index or keyword. |
| `oc tpesa pdf extract` | `{pdf_path}` (required), `--output`/`-o` | Alias of `oc tpesa extract`. |
| `oc tpesa pdf heatsheet` | `{pdf_path}` (required), `--output`/`-o` | Alias of `oc tpesa heatsheet`. |

### 3.9 `lion`

Source: Lion Cup (幼獅盃, local PDF files). Code: `cli/lion.py`.

| Subcommand | Key arguments and options | Description |
| :--- | :--- | :--- |
| `oc lion heatsheet` | `{pdf_path}` (required), `--output`/`-o` | Parse Lion Cup heat sheet PDF into CSV. |
| `oc lion extract` | `{pdf_path}` (required), `--output`/`-o` | Extract Lion Cup results or auto-detected heat sheet to CSV. |

### 3.10 `xports`

Source: XPORTS Google Sheets. Code: `cli/xports.py`.

| Subcommand | Key options | Description |
| :--- | :--- | :--- |
| `oc xports get` | `--spreadsheet-id` (required, prompts if omitted), `--output` (default `xports_results.csv`) | Download sheets and save results and `_events.csv`. |

### 3.11 `zmax`

Source: ZMAX Google Drive PDFs. Code: `cli/zmax.py`.

| Subcommand | Key arguments and options | Description |
| :--- | :--- | :--- |
| `oc zmax ls` | `--folder-id` (env `ZMAX_FOLDER_ID`) | List PDF files in the ZMAX Google Drive folder. |
| `oc zmax get` | `[file_id_or_name]`, `--all`, `--output-dir` (default `.`), `--folder-id` (env `ZMAX_FOLDER_ID`) | Download one or all PDFs from Drive. |
| `oc zmax extract` | `[pdf_path]`, `--index`, `--all`, `--output`, `--folder-id` (env `ZMAX_FOLDER_ID`) | Extract local or downloaded ZMAX PDFs to CSV. |

### 3.12 `ntcs`

Source: New Taipei City Sports (`sports.spnet.tw`). Code: `cli/ntcs.py`.

| Subcommand | Key options | Description |
| :--- | :--- | :--- |
| `oc ntcs ls` | `--years-back` (default `10`) | Probe valid ROC years in descending order. |
| `oc ntcs get` | `--year` (default `"114"`), `--output-dir` (default `.`), `--cache-dir` | Fetch all swimming results for the given ROC year. |

### 3.13 `tycs`

Source: Taoyuan City Sports (`search.taoyuansport.org.tw`). Code: `cli/tycs.py`.

| Subcommand | Key options | Description |
| :--- | :--- | :--- |
| `oc tycs get` | `--year` (default `"115"`), `--competition-id`, `--output`, `--group-filter` | Fetch swimming results for one competition. |
