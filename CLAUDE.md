# Claude Code conventions for this project

## Project context
This is a property data extraction pipeline. Scrapes county property appraiser sites with Playwright, extracts structured data via Claude tool use with per-field confidence scoring, validates with Pydantic, routes based on confidence to auto-approve, human review, or reject lanes. Three entry points (FastAPI, MCP server, Streamlit dashboard) feed one orchestrator.

## Code style
- Python 3.11+, full type annotations on every function (mypy strict mode)
- Pydantic v2 syntax (model_validator, field_validator, ConfigDict)
- Async-first: prefer `async def` and `await` for IO; sync only when the underlying library forces it
- Structured logging via structlog, never `print()` or bare `logging`
- Errors are structured: catch, log with context, route to a documented failure path; never let exceptions crash the orchestrator
- Imports: stdlib, third-party, local — three groups separated by blank lines

## Testing
- Unit tests for every pure function and every Pydantic validator
- Integration tests for every FastAPI endpoint via TestClient
- Evals (LLM quality) live in `tests/evals/` and run against the real Anthropic API, not mocked
- Use `@pytest.mark.unit`, `@pytest.mark.integration`, `@pytest.mark.eval` markers

## Architecture rules
- Single source of truth: Pydantic schemas drive Claude tool definitions, FastAPI request/response models, MCP tool signatures, and the trace store
- Every boundary in the system has a typed shape (no raw dicts crossing layers)
- Per-county adapters implement the abstract `Adapter` base; the pipeline never imports adapters directly
- The orchestrator is the only place that makes routing decisions; the API and MCP layers just call it
- No business logic in the API layer or MCP layer — they are thin wrappers

## Out of scope for this demo
- Real production auth (basic API key dependency only)
- Real horizontal scaling (single-process is fine)
- More than two county adapters
