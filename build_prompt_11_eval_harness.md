# Build Prompt 11 of 13 — Eval Harness

Stored for reference. Full prompt provided by user in session.

## What this builds

Evaluation harness with golden test cases for scoring pipeline accuracy, per-field confidence calibration, and LLM-as-judge for fuzzy fields.

## Files created/modified

1. `tests/evals/cases/sarasota_sample.json` — Sarasota gov building (1660 Ringling Blvd)
2. `tests/evals/cases/sarasota_admin.json` — Sarasota County Admin Center (2200 Ringling Blvd)
3. `tests/evals/cases/sarasota_appraiser.json` — Sarasota County Property Appraiser office (2001 Adams Ln)
4. `tests/evals/cases/miami_dade_sample.json` — Miami-Dade County gov building (111 NW 1st St)
5. `tests/evals/runner.py` — Eval harness with field scoring (exact, range, regex, LLM-judge) and calibration report
6. `tests/evals/test_eval_run.py` — pytest entry point with `@pytest.mark.eval`

## Verification results

- mypy: Success, no issues found in 23 source files
- ruff: All checks passed
- pytest (unit+integration): 67 passed in 1.71s
- pytest --collect-only -m eval: 1 test collected (eval harness runs all 4 cases)
- Eval marker already registered in pyproject.toml
