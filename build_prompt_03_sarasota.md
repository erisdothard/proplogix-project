# Build Prompt 3 of 13 — Sarasota County Adapter (Playwright)

Stored for reference. Full prompt provided by user in session.

## What this builds

Real Playwright scraper for Sarasota County property appraiser site, establishing the pattern for all county adapters.

## Files created/modified

1. `src/proplogix/adapters/sarasota.py` — Full async Playwright adapter with robots.txt, rate limiting, retry
2. `tests/unit/test_sarasota_adapter.py` — 7 unit tests (all mocked, no network)

## Verification results

- mypy: Success, no issues found in 23 source files
- ruff: All checks passed
- pytest: 28 passed in 0.75s (21 model + 7 sarasota)

## Selector notes

Sarasota site selectors are best-guess based on common patterns:
- Address input: `input[name='address'], input#address, input[type='search']`
- Submit: `button[type='submit'], input[type='submit']`
- These WILL need verification on first real end-to-end run with a live address.
