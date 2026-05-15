# Build Prompt 6 of 13 — Router + Orchestrator

Stored for reference. Full prompt provided by user in session.

## What this builds

1. Pure routing function (confidence -> disposition)
2. Full agentic orchestrator loop (scrape -> extract -> validate -> route -> persist)
3. Typed extractor stub with ExtractionResult dataclass

## Files created/modified

1. `src/proplogix/pipeline/router.py` — Pure routing function
2. `src/proplogix/pipeline/orchestrator.py` — Full agentic loop
3. `src/proplogix/pipeline/extractor.py` — Typed stub with ExtractionResult
4. `tests/unit/test_router.py` — 8 tests (boundaries, weakest field)
5. `tests/unit/test_orchestrator.py` — 4 tests (happy path, scrape fail, extract fail, unknown county)

## Verification results

- mypy: Success, no issues found in 23 source files
- ruff: All checks passed
- pytest: 46 passed in 0.78s
- router.py coverage: 100%
- orchestrator.py coverage: 100%
