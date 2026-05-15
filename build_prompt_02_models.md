# Build Prompt 2 of 13 — Pydantic Models & Adapter Base

Prompt stored for reference. See build_prompt_01_scaffold.md for format.

## What this prompt builds

All Pydantic domain models, API request/response models, abstract adapter base class, adapter registry, county adapter stubs, and 21 unit tests.

## Files created/modified

1. `src/proplogix/pipeline/models.py` — Domain models (FieldExtraction, PropertyRecord, ScrapeResult, ValidationResult, RouteDecision, StepTrace, ExtractionJob, enums)
2. `src/proplogix/api/models.py` — API models (ExtractRequest, JobStatus, JobListItem, JobListResponse, CountyInfo, MetricsResponse, HealthResponse, ErrorResponse)
3. `src/proplogix/adapters/base.py` — Abstract Adapter ABC
4. `src/proplogix/adapters/__init__.py` — Adapter registry + get_adapter()
5. `src/proplogix/adapters/sarasota.py` — SarasotaAdapter stub
6. `src/proplogix/adapters/miami_dade.py` — MiamiDadeAdapter stub
7. `tests/unit/test_models.py` — 21 unit tests covering all model validations

## Verification results

- mypy: Success, no issues found in 23 source files
- ruff: All checks passed
- pytest: 21 passed in 0.47s
- pipeline/models.py coverage: 100%
- api/models.py coverage: 100%
