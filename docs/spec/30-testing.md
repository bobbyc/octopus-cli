# Testing Strategy and Guardrails

## 1. Test rules

- **REQ-TEST-001**: All tests run offline using fixtures under `test/fixtures/` and `test/samples/` or synthetic test rows. Tests never send real network requests.
- **REQ-TEST-002**: `test/conftest.py` installs an autouse fixture (`block_network_connections`) that blocks outbound `AF_INET` and `AF_INET6` socket connections during `pytest`.
- **REQ-TEST-003**: Test fixtures, samples and test code contain fake names, fake school names, zeroed phone numbers, placeholder emails (`contact@example.org`) and no local user home paths.
- **REQ-TEST-004**: `scripts/check_guardrails.py` verifies privacy, secret patterns, required community files, `AGENTS.md`/`CLAUDE.md` alignment, markdown links, example configs and CLI-to-spec coverage.
- **REQ-TEST-005**: `test/test_guardrails.py` enforces privacy checks, required files, example config loading, module import smoke tests and `oc <group> --help` smoke tests inside `pytest`.

## 2. Running tests and verification

Run the full verification harness locally:

```bash
./scripts/verify.sh
```

Or run individual checks:

```bash
uv run pytest -q
uv run python scripts/check_guardrails.py --strict
uv run python -m compileall -q src test scripts
```

## 3. Test suite inventory

| Area | Test files | Fixture folder |
| :--- | :--- | :--- |
| Guardrails & CLI smoke | `test/test_guardrails.py`, `test/test_path_safety.py`, `test/test_schema.py` | `examples/` |
| Configuration package | `test/test_config_exceptions.py`, `test/test_config_loader.py`, `test/test_config_merge_config.py`, `test/test_config_records_config.py` | `test/fixtures/config/`, `examples/` |
| CTSA | `test/test_ctsa_fixture_first_crawler.py`, `test/test_ctsa_report_page.py`, `test/test_ctsa_report_score_simple_test.py`, `test/test_ctsa_team_report_fixture_first.py`, `test/crawler/test_ctsa_team_inquiry_parsers.py` | `test/fixtures/ctsa/`, `test/fixtures/ctsa_team/`, `test/samples/` |
| KCSAT family | `test/test_kcsat_parser.py`, `test/test_kcsat_origin.py`, `test/test_kcsat_kaohsiung_parser.py`, `test/test_kcsat_swim6_parser.py`, `test/test_kcsat_swim7_parser.py` | `test/fixtures/kcsat*/` |
| KMAF | `test/test_kmaf_parser.py` | `test/fixtures/kmaf/` |
| TSA | `test/crawler/test_tsa_offline.py` | `test/fixtures/tsa/` |
| TP (DSport, ESport, Sport) | `test/test_tp_dsport_parser.py`, `test/test_tp_dsport_teamview_parser.py`, `test/test_tp_esport_parser.py`, `test/test_tp_cli_offline.py`, `test/test_tp_sport_api.py`, `test/test_tp_sport_comprehensive.py`, `test/test_tp_sport_report_page.py` | `test/fixtures/tp_dsport/`, `test/fixtures/tp_esport/`, `test/fixtures/tp_sport/`, `test/samples/` |
| TYCS | `test/test_tycs_parser.py` | `test/fixtures/tycs/` |
| TPESA & Lion Cup PDF | `test/test_tpesa_heatsheet.py`, `test/test_lion_parser.py` | Synthetic mocked rows |
| XPORTS | `test/test_xports_parser.py` | Inline synthetic CSV |

## 4. Known coverage gaps

- `ntcs` (`crawler/ntcs.py`) and `zmax` (`crawler/zmax.py`, `tool/zmax_pdf_converter.py`) currently have no dedicated parser unit tests or fixtures.
