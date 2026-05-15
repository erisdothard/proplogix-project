# Build Prompt 4 of 13 — Miami-Dade County Adapter (Playwright)

Stored for reference. Full prompt provided by user in session.

## What this builds

Second Playwright scraper proving the adapter abstraction works across counties.

## Files created/modified

1. `src/proplogix/adapters/miami_dade.py` — Full async Playwright adapter mirroring Sarasota pattern
2. `tests/unit/test_miami_dade_adapter.py` — 6 unit tests (all mocked, no network)

## Verification results

- mypy: Success, no issues found in 23 source files
- ruff: All checks passed
- pytest: 34 passed in 0.55s (21 model + 7 sarasota + 6 miami-dade)

## Notes

- Reuses RobotsTxtDisallowedError, ScrapeFailedError, USER_AGENT from sarasota module
- robots.txt check uses line-by-line parsing (same fix applied in prompt 3)
- Also checks path-specific `Disallow: /Apps/PA` for Miami-Dade
- Selectors will need tuning on first real end-to-end run
