# Build Prompt 1 of 13 — Full Project Scaffold

## How to use this

1. In Antigravity, create a new folder called `proplogix-extraction-pipeline`
2. Open it as your workspace
3. Open Claude Code in the terminal inside that folder
4. Copy the entire prompt block below (everything between the two `````` lines) and paste it into Claude Code
5. Let it complete
6. Report back with the verification output

---

## What this prompt builds

A complete, lintable, type-checked Python project scaffold with:

- `pyproject.toml` with all runtime + dev dependencies, mypy strict mode, pytest, ruff config
- Full directory structure: `src/proplogix/{api, pipeline, adapters, observability, mcp_server, dashboard}` plus `tests/{unit, integration, evals}` and `docs/`
- Working `config.py` (Pydantic-settings) and `conftest.py` (pytest fixtures stub)
- `.env.example`, `.gitignore`, `Dockerfile`
- `README.md`, `LICENSE` (MIT), `CLAUDE.md` (project conventions for the agent)
- Empty `docs/ARCHITECTURE.md` and `docs/ADDING_A_COUNTY.md` placeholders

No business logic yet. Just the structure, everything wired so mypy, ruff, and pytest can all run cleanly on day one.

---

## The prompt — paste this entire block into Claude Code

````
Set up a Python 3.11+ project called `proplogix-extraction-pipeline`. This is a property data extraction system that scrapes county property appraiser websites, uses Claude to extract structured data with per-field confidence scoring, and routes uncertain results for human review. Three entry points (FastAPI for developers, MCP server for AI agents, Streamlit dashboard for humans) feed a shared orchestrator that runs the agentic pipeline.

Build a complete, lintable, type-checked scaffold. Do not implement any business logic yet — just create the structure and verify it parses cleanly.

## 1. pyproject.toml

```toml
[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "proplogix-extraction-pipeline"
version = "0.1.0"
description = "Property data extraction system with per-county adapters, Claude extraction, confidence scoring, and human-in-the-loop review"
readme = "README.md"
requires-python = ">=3.11"
license = { text = "MIT" }
authors = [{ name = "Eris Dothard" }]
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.32",
    "playwright>=1.48",
    "anthropic>=0.39",
    "pydantic>=2.9",
    "pydantic-settings>=2.6",
    "structlog>=24.4",
    "aiosqlite>=0.20",
    "streamlit>=1.40",
    "mcp>=1.0",
    "httpx>=0.27",
    "aiolimiter>=1.1",
    "tenacity>=9.0",
    "robotspy>=0.10",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.3",
    "pytest-asyncio>=0.24",
    "pytest-cov>=6.0",
    "mypy>=1.13",
    "ruff>=0.7",
    "pre-commit>=4.0",
]

[tool.setuptools.packages.find]
where = ["src"]

[tool.mypy]
python_version = "3.11"
strict = true
ignore_missing_imports = true
warn_unused_ignores = true
warn_return_any = true
disallow_untyped_defs = true

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
addopts = "--cov=src/proplogix --cov-report=term-missing -ra"
markers = [
    "unit: fast deterministic tests",
    "integration: end-to-end tests requiring services",
    "eval: LLM quality evaluation tests, slower and call real APIs",
]

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "N", "UP", "B", "A", "C4", "PT", "SIM", "RUF"]
ignore = ["E501"]

[tool.ruff.lint.per-file-ignores]
"tests/**/*.py" = ["S101"]
```

## 2. Directory structure

Create these directories and empty `__init__.py` files. Each `__init__.py` should contain exactly one one-line module docstring describing the package.

```
src/proplogix/__init__.py
src/proplogix/config.py
src/proplogix/api/__init__.py
src/proplogix/api/main.py
src/proplogix/api/routes.py
src/proplogix/api/models.py
src/proplogix/api/dependencies.py
src/proplogix/pipeline/__init__.py
src/proplogix/pipeline/orchestrator.py
src/proplogix/pipeline/extractor.py
src/proplogix/pipeline/router.py
src/proplogix/pipeline/models.py
src/proplogix/adapters/__init__.py
src/proplogix/adapters/base.py
src/proplogix/adapters/sarasota.py
src/proplogix/adapters/miami_dade.py
src/proplogix/observability/__init__.py
src/proplogix/observability/tracing.py
src/proplogix/observability/store.py
src/proplogix/mcp_server/__init__.py
src/proplogix/mcp_server/server.py
src/proplogix/dashboard/__init__.py
src/proplogix/dashboard/app.py
tests/__init__.py
tests/conftest.py
tests/unit/__init__.py
tests/integration/__init__.py
tests/evals/__init__.py
tests/evals/cases/.gitkeep
tests/evals/golden_outputs/.gitkeep
docs/
```

For `src/proplogix/config.py`, write a minimal working file:

```python
"""Application configuration loaded from environment variables."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from environment."""

    anthropic_api_key: str = ""
    log_level: str = "INFO"
    database_url: str = "sqlite+aiosqlite:///./traces.db"
    scrape_rate_limit_seconds: float = 2.0
    max_retries: int = 3
    token_budget_per_job: int = 10_000
    daily_cost_cap_usd: float = 50.0

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
```

For `tests/conftest.py`, write a minimal stub:

```python
"""Shared pytest fixtures."""
import pytest


@pytest.fixture
def sample_address() -> str:
    """A reusable test address."""
    return "123 Main St"
```

## 3. .env.example

```
ANTHROPIC_API_KEY=
LOG_LEVEL=INFO
DATABASE_URL=sqlite+aiosqlite:///./traces.db
SCRAPE_RATE_LIMIT_SECONDS=2
MAX_RETRIES=3
TOKEN_BUDGET_PER_JOB=10000
DAILY_COST_CAP_USD=50
```

## 4. .gitignore

Use a standard Python `.gitignore` plus these extras:
```
.env
*.db
*.db-journal
.venv/
__pycache__/
.mypy_cache/
.pytest_cache/
.ruff_cache/
htmlcov/
.coverage
*.log
.DS_Store
.idea/
.vscode/
```

## 5. Dockerfile

```dockerfile
FROM python:3.11-slim AS base

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    wget gnupg ca-certificates fonts-liberation libasound2 libatk-bridge2.0-0 \
    libatk1.0-0 libcups2 libdbus-1-3 libdrm2 libgbm1 libnspr4 libnss3 \
    libxcomposite1 libxdamage1 libxfixes3 libxkbcommon0 libxrandr2 \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --no-cache-dir -e .
RUN playwright install --with-deps chromium

EXPOSE 8000

CMD ["uvicorn", "proplogix.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

## 6. README.md

```markdown
# PropLogix Extraction Pipeline

A configurable property data extraction system. Per-county adapters on top of a shared agentic pipeline that scrapes county property appraiser sites, extracts structured data with Claude, scores confidence per field, and routes uncertain results for human review.

## Architecture

Three entry points feed a shared orchestrator:

- **FastAPI gateway** — HTTP API for developer and system integrations
- **MCP server** — Model Context Protocol server exposing the pipeline as tools for AI agents
- **Streamlit dashboard** — live observability for humans

The orchestrator runs a five-step agentic loop: scrape (Playwright) → schema (Pydantic) → extract (Claude tool use) → validate (Pydantic) → route (confidence-based). Every step emits structured telemetry to a trace store. Failed and low-confidence jobs route to a review queue with logged reasons.

## Quick start

```bash
pip install -e ".[dev]"
playwright install chromium
cp .env.example .env  # add your ANTHROPIC_API_KEY
uvicorn proplogix.api.main:app --reload
```

Visit `http://localhost:8000/docs` for the API.

## Layout

- `src/proplogix/api/` — FastAPI gateway
- `src/proplogix/pipeline/` — orchestrator, extractor, router, models
- `src/proplogix/adapters/` — per-county Playwright adapters
- `src/proplogix/observability/` — structured logging, trace store
- `src/proplogix/mcp_server/` — MCP server wrapping the pipeline
- `src/proplogix/dashboard/` — Streamlit dashboard
- `tests/unit/` — fast unit tests
- `tests/integration/` — end-to-end tests via FastAPI TestClient
- `tests/evals/` — LLM quality evaluation harness with golden set

## Docs

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/ADDING_A_COUNTY.md](docs/ADDING_A_COUNTY.md)

## License

MIT
```

## 7. LICENSE (MIT)

Standard MIT license text, copyright Eris Dothard, current year.

## 8. CLAUDE.md

```markdown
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
```

## 9. docs/ARCHITECTURE.md and docs/ADDING_A_COUNTY.md

Create both files with just an H1 heading and a single placeholder sentence. They will be filled in at the end of the build.

## After creating all files

Run these and report exact output:

```bash
pip install -e ".[dev]"
playwright install chromium
mypy src/
ruff check src/ tests/
pytest --collect-only
```

If mypy reports errors on empty modules, that is expected — confirm it at least parses every file. If ruff or pytest --collect-only have errors, fix them.

Then run `tree -L 3 src tests docs` (or `find src tests docs -type f` if tree is unavailable) and report the file tree.
````

---

## Verification checklist

After Claude Code finishes, report these six items:

1. Did `pip install -e ".[dev]"` succeed?
2. Did `playwright install chromium` succeed?
3. mypy output — any errors?
4. ruff output — any errors?
5. `pytest --collect-only` output — clean?
6. The final file tree

If anything failed, paste the error and we diagnose before moving to Prompt 2.
