# Contributing

The maintainer gives no guarantee of review time. Pull requests are welcome.

## Set up

```bash
uv sync
uv run pytest
```

## Rules

- Tests must run offline. Never call a live site in a test.
- Use fixtures with fake data. Do not commit real names, phone numbers, emails or local paths.
- Keep the spec in `docs/spec/` in sync with behaviour. Write it in ASD-STE100 style.
- Read [AGENTS.md](AGENTS.md) for the code layout and conventions.

## Add a new site crawler

1. Add `src/octopus_cli/crawler/<site>.py`. Keep parsing in pure functions that take HTML, JSON or rows.
2. Add `src/octopus_cli/cli/<site>.py` with a Typer app. Register it in `cli/main.py`.
3. Output the standard CSV columns. See `docs/spec/02-data-model.md`.
4. Save a small fixture under `test/fixtures/<site>/`. Replace all personal data with fake values.
5. Add `test/test_<site>_parser.py` that reads the fixture only.
6. Add `docs/spec/10-source-<site>.md`.

## Responsible crawling

Respect each site's terms of use. Keep request rates low. Do not add code that avoids
logins, CAPTCHAs or other access controls.
