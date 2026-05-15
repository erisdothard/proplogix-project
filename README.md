# PropLogix Extraction Pipeline

A property data extraction system. Per-county adapters on top of a shared agentic pipeline that scrapes county property appraiser sites with Playwright, extracts structured data with Claude (tool use + per-field confidence scoring), validates with Pydantic, and routes uncertain results to human review.

Built as an interview project demonstrating the engineering practices in PropLogix's AI Automation Engineer role: structured outputs, prompt engineering, agentic orchestration, observability, evaluation, and operational safety.

## Three entry points, one orchestrator

| Door | For | Use |
|------|-----|-----|
| **FastAPI** at `http://localhost:8000` | Developers and external systems | Predictable HTTP integration |
| **MCP server** via stdio | AI agents | Tool calls from Claude Code, Claude Desktop, internal agents |
| **Streamlit dashboard** at `http://localhost:8501` | Humans | Live monitoring, trends, drift detection |

All three feed the same orchestrator that runs the agentic loop.

## The pipeline

1. **Scrape** — Playwright opens a real browser, navigates, captures rendered HTML
2. **Schema** — Pydantic schema becomes Claude's tool input definition
3. **Extract** — Claude returns structured data with per-field confidence and reason
4. **Validate** — Pydantic checks the response (shape, types, business rules)
5. **Route** — Weakest field's confidence picks the lane: auto-approve (≥80), human review (50-79), reject (<50)

Every step writes a structured trace record. Failures become structured failure records, not crashes.

## Quick start

```bash
# 1. Clone and install
git clone https://github.com/erisdothard/proplogix-extraction-pipeline.git
cd proplogix-extraction-pipeline
pip install -e ".[dev]"
playwright install chromium

# 2. Configure
cp .env.example .env
# Edit .env to add your ANTHROPIC_API_KEY

# 3. Run the API
uvicorn proplogix.api.main:app --reload

# 4. (Separate terminal) Run the dashboard
streamlit run src/proplogix/dashboard/app.py

# 5. (Separate terminal) Try an extraction
curl -X POST http://localhost:8000/extract \
  -H "Content-Type: application/json" \
  -d '{"address": "1660 Ringling Blvd, Sarasota, FL 34236", "county_code": "sarasota_fl"}'
```

Then visit:
- `http://localhost:8000/docs` for the API documentation
- `http://localhost:8501` for the live dashboard

## Layout

```
src/proplogix/
├── api/              # FastAPI gateway: routes, request/response models, auth dependency
├── pipeline/         # Orchestrator, Claude extractor, router, domain models
├── adapters/         # Per-county Playwright adapters (Sarasota, Miami-Dade)
├── observability/    # structlog config, SQLite trace store
├── mcp_server/       # MCP server exposing the pipeline as agent tools
├── dashboard/        # Streamlit live dashboard
└── config.py         # Pydantic-settings configuration

tests/
├── unit/             # Fast, isolated tests for every layer
├── integration/      # End-to-end tests via FastAPI TestClient
└── evals/            # LLM quality evaluation harness with golden set
```

## Tech stack

- **Python 3.11+** with strict mypy and ruff
- **FastAPI** for the developer-facing HTTP gateway
- **Pydantic v2** as the single source of truth across every layer
- **Playwright** for browser automation (JS-rendered county sites)
- **Anthropic Claude** (Sonnet 4.5) via official SDK with tool use, temperature=0
- **MCP** (Model Context Protocol) for agent-callable tools
- **structlog** for structured logging
- **aiosqlite** for the trace store (Postgres-ready in production)
- **Streamlit** for the dashboard
- **pytest** with asyncio support, separate unit/integration/eval test layers
- **tenacity** for retries, **aiolimiter** for rate limiting

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — full system design, the principle of one source of truth, the five-step loop, and why three doors
- [docs/ADDING_A_COUNTY.md](docs/ADDING_A_COUNTY.md) — concrete walkthrough for adding a new county adapter

## Screenshots

### API documentation
![FastAPI docs](docs/api_docs.png)

### Live dashboard
![Streamlit dashboard](docs/dashboard_populated.png)

### Confidence trends
![Confidence over time](docs/confidence_chart.png)

## Testing

```bash
# Type check
mypy src/

# Lint
ruff check src/ tests/

# Unit tests (fast, no network)
pytest tests/unit/ -v

# Integration tests (no network, mocked Claude/adapters)
pytest tests/integration/ -v

# Evals (real Claude API, real county sites — slow)
pytest tests/evals/ -v -m eval -s
```

## License

MIT — see [LICENSE](LICENSE).

## About

Built by Eris Dothard (@erisdothard) as an interview project for PropLogix's AI Automation Engineer role. The system architecture, all five Anthropic certifications it demonstrates (Claude API, MCP, MCP Advanced, Claude Code), and the engineering choices were the work; Claude Code accelerated the implementation under direction.
