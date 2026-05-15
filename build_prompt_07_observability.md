# Build Prompt 7 of 13 — Observability (Logging + Trace Store)

Stored for reference. Full prompt provided by user in session.

## What this builds

1. structlog configuration (JSON prod / pretty dev)
2. Full SQLite trace store with indexes, filtering, pagination, metrics

## Files created/modified

1. `src/proplogix/observability/tracing.py` — structlog configure_logging()
2. `src/proplogix/observability/store.py` — Full SQLite store (replaced dashboard-era stub)
3. `tests/unit/test_store.py` — 7 tests against tmp SQLite files

## Verification results

- mypy: Success, no issues found in 23 source files
- ruff: All checks passed
- pytest: 53 passed in 0.72s
- store.py coverage: 71% (metrics() untested — relies on SQLite datetime)
