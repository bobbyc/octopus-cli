# Octopus CLI: As-Built Specification

This folder contains the as-built specification of the `octopus-cli` project.
The specification records what the code does today. It does not record plans or wishes.

The project gives the `oc` command. The command gets public results from Taiwanese swimming competition web sites. The command writes the results to CSV files.

## Document index

| File | Subject |
| :--- | :--- |
| [00-overview.md](00-overview.md) | Purpose, scope, non-goals, architecture, data flow |
| [01-cli-reference.md](01-cli-reference.md) | All `oc` command groups, subcommands, options and outputs |
| [02-data-model.md](02-data-model.md) | Standard CSV schemas, time format, dataclasses |
| [03-configuration.md](03-configuration.md) | The `config` package (merge and personal records configuration) |
| [10-source-ctsa.md](10-source-ctsa.md) | Source: CTSA (`ctsa.utk.com.tw`) |
| [10-source-tpesa.md](10-source-tpesa.md) | Source: TPESA (`www.tpesa.org.tw`, PDF files) |
| [10-source-tp.md](10-source-tp.md) | Source: TP DSport, TP ESport and TP Sport |
| [10-source-kcsat.md](10-source-kcsat.md) | Source: KCSAT family (`swim*.kcsat.org`) |
| [10-source-kmaf.md](10-source-kmaf.md) | Source: KMAF (`kcc.nowforyou.com`) |
| [10-source-tsa.md](10-source-tsa.md) | Source: TSA (`www.tainanswim.com.tw`) |
| [10-source-ntcs.md](10-source-ntcs.md) | Source: NTCS (`sports.spnet.tw`) |
| [10-source-tycs.md](10-source-tycs.md) | Source: TYCS (`search.taoyuansport.org.tw`) |
| [10-source-xports.md](10-source-xports.md) | Source: XPORTS (Google Sheets) |
| [10-source-zmax.md](10-source-zmax.md) | Source: ZMAX (Google Drive, PDF files) |
| [10-source-lion.md](10-source-lion.md) | Source: Lion Cup (幼獅盃, PDF files) |
| [20-utilities.md](20-utilities.md) | Top-level scripts and the `tool` package |
| [30-testing.md](30-testing.md) | Test strategy, fixtures, test commands |
| [glossary.md](glossary.md) | English and Traditional Chinese terminology |

## Writing standard: ASD-STE100

These documents follow ASD-STE100 Simplified Technical English (STE), Issue 9.
STE makes technical text clear for readers who do not speak English as a first language. It also makes text easy to translate.

The documents apply these STE rules:

1. Use short sentences. A procedural sentence has a maximum of 20 words. A descriptive sentence has a maximum of 25 words.
2. Write one instruction in one sentence.
3. Use the active voice.
4. Use the imperative form for procedures (for example, "Run the command.").
5. Use the simple present tense for descriptions.
6. Do not use `-ing` words as nouns where possible.
7. Use approved words with one meaning only. For example, use "get" only for "receive" or "obtain".
8. Write a maximum of six sentences in one paragraph.
9. Use lists and tables for related items.
10. Keep technical names verbatim in backticks. This includes commands, flags, file names, URLs, CSV column names and code identifiers.

Technical names are not STE words. They are technical names and technical verbs that come from the code or from the source web sites. Chinese labels from the source web sites stay in Chinese. The [glossary](glossary.md) gives an English term and a definition for each label.

## Conventions

| Convention | Meaning |
| :--- | :--- |
| `oc ctsa get` | A command that you type in a terminal. |
| `--output-dir` | A command option (flag). |
| `名次` | A CSV column name or a label from a source web site. |
| `<swimmer name>` | A placeholder. Replace it with a real value. |
| ROC year | Year of the Republic of China calendar. ROC year = AD year − 1911. For example, `114` is 2025. |
| "The system" | The `octopus-cli` package as a whole. |
| "The command" | One `oc` subcommand. |

The specification does not contain real person names, real team rosters, local file paths or e-mail addresses. Examples use placeholders.

## Requirement ID scheme

Each testable statement has a requirement ID. The format is `REQ-<AREA>-<NNN>`.

| Area code | Scope |
| :--- | :--- |
| `GEN` | General behaviour of the system |
| `CLI` | Command-line interface (common rules) |
| `DATA` | Data model and CSV schemas |
| `TIME` | Time format normalization |
| `CFG` | Configuration package |
| `CTSA` | CTSA source |
| `TPESA` | TPESA source |
| `TPDS` | TP DSport source |
| `TPES` | TP ESport source |
| `TPS` | TP Sport source |
| `KCSAT` | KCSAT family sources |
| `KMAF` | KMAF source |
| `TSA` | TSA source |
| `NTCS` | NTCS source |
| `TYCS` | TYCS source |
| `XPORTS` | XPORTS source |
| `ZMAX` | ZMAX source |
| `LION` | Lion Cup source |
| `UTIL` | Utility scripts and the `tool` package |
| `TEST` | Test suite |

A requirement statement starts with "The system", "The command", or the name of a module or class. Each statement describes one behaviour that a test can examine.

> [!NOTE]
> Some requirements describe behaviour that looks like a defect. The specification records this behaviour as it is. These items have the label **Known issue**.
