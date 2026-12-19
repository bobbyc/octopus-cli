# AGENTS.md

Guide for coding agents (and humans) that work in this repository.
`CLAUDE.md` is a link to this file. Edit only `AGENTS.md`.

## Project

`octopus-cli` (command `oc`) crawls public Taiwanese swimming competition results and writes
standard CSV files. It is a Typer + Rich CLI. There is no TUI.
License: MIT. No maintenance guarantee. Python 3.10 or newer.

## Layout

```text
src/octopus_cli/
  cli/        Typer apps, one file per source. Registered in cli/main.py
  crawler/    Fetching and parsing per source. Pure parse functions + API handlers
  tool/       PDF and dataframe helpers
  config/     Typed config classes (merge config, personal records config)
  *.py        Report and merge scripts that use config/
test/         pytest tests. Offline only. Fixtures in test/fixtures, samples in test/samples
examples/     Fake example config files
docs/spec/    As-built specification (ASD-STE100)
.agent/skills Domain notes for swimming terms
```

## Commands

```bash
uv sync                                  # install
uv run pytest -q                         # run all tests (must pass, must stay offline)
uv run python scripts/check_guardrails.py --strict  # run privacy, link, and spec guardrails
./scripts/verify.sh                      # run full verification harness (compileall + guardrails + pytest)
uv run oc --help                         # CLI entry
```

## Rules

1. **Offline tests.** A test must never call the network. Parse fixtures from `test/fixtures`.
2. **No personal data.** Never add real swimmer names, coach names, phone numbers, emails,
   addresses or local home paths to code, tests, fixtures or docs. Use fake values
   such as `王範例`, `範例國小`, `contact@example.org`.
3. **No access-control bypass.** Do not add code that avoids logins, CAPTCHAs, rate limits or
   robots rules. Keep crawl request rates low.
4. **Standard output.** New crawlers output the standard CSV columns:
   `名次, 歲級, 項目, 姓名, 單位名稱, 比賽成績, 備註, 賽事, 賽制`. Normalize times with
   `crawler/time.py` to `HH:MM:SS.ss`.
5. **Keep spec in sync.** When behaviour changes, update `docs/spec/`. Write in ASD-STE100
   Simplified Technical English: short sentences, active voice, one idea per sentence,
   consistent terms, code names verbatim in backticks.
6. **Separate parsing from fetching.** Put parsing in functions that take HTML, JSON or rows,
   so tests need no network.
7. **Do not commit generated data.** `cache/` and `output/` are git-ignored.
8. **Keep changes small.** Match the existing style. Do not reformat unrelated code.

## Add a new source

See [CONTRIBUTING.md](CONTRIBUTING.md#add-a-new-site-crawler).

## Domain terms

Use the terms in `.agent/skills/swimming_context/SKILL.md` and `docs/spec/glossary.md`
(for example: meet, event, heat, lane, 歲級, 項次).
