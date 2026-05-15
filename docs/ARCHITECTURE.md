# Architecture

A property data extraction pipeline. Three entry points (FastAPI for developers, MCP server for AI agents, Streamlit dashboard for humans) feed one orchestrator that runs a five-step agentic loop: scrape, schema, extract, validate, route.

## System diagram

```
┌──────────────────────────────────────────────────────────────────┐
│                     Operational safety                            │
│       rate limits • retries • budgets • robots.txt • ToS          │
│                                                                   │
│   ┌──────────┐    ┌──────────┐    ┌─────────────┐                │
│   │ FastAPI  │    │   MCP    │    │  Streamlit  │                │
│   │  (devs)  │    │ (agents) │    │  (humans)   │                │
│   └────┬─────┘    └────┬─────┘    └──────┬──────┘                │
│        │               │                  │                       │
│        └───────────────┴──────────────────┘                       │
│                        │                                          │
│                  ┌─────▼──────┐                                   │
│                  │ Orchestrator│                                  │
│                  └─────┬──────┘                                   │
│                        │                                          │
│        ┌───────────────▼───────────────┐                          │
│        │  1. Playwright scrape          │                          │
│        │  2. Pydantic schema definition │                          │
│        │  3. Claude tool-use extract    │                          │
│        │  4. Pydantic validation        │                          │
│        │  5. Confidence-based routing   │                          │
│        └───────────────┬───────────────┘                          │
│                        │                                          │
│        ┌───────────────┼────────────────┐                         │
│        ▼               ▼                ▼                         │
│  ┌───────────┐  ┌───────────┐  ┌────────────┐                    │
│  │auto_approve│  │human_review│  │   reject   │                  │
│  └───────────┘  └───────────┘  └────────────┘                    │
│                                                                   │
│   Observability: every step writes to SQLite trace store          │
│   Evaluation: golden cases scored nightly with LLM-as-judge       │
│                                                                   │
└──────────────────────────────────────────────────────────────────┘
```

## Core principle: single source of truth

Pydantic schemas drive everything:

- Tool input schema given to Claude (forces structured output)
- Validation of Claude's response (catches anything the model fudged)
- FastAPI request and response models (catches bad input and protects callers)
- MCP tool input/output schemas (agents see typed contracts)
- Trace store row format (search and filter by typed fields)

Same class definitions in `src/proplogix/pipeline/models.py` flow through every layer. Change a field once; every layer updates.

## The five-step agentic loop

| Step | What happens | Who does it |
|------|--------------|-------------|
| 1. Scrape | Playwright opens a real browser, navigates to the county site, runs the search, captures rendered HTML | Per-county adapter |
| 2. Schema | The PropertyRecord Pydantic class is converted to a JSON schema and passed to Claude as the tool input | Extractor builds it |
| 3. Extract | Claude reads the HTML, calls the `record_property` tool, returns structured data with per-field confidence and reason | Claude API (temperature=0, tool use forced) |
| 4. Validate | Pydantic validates Claude's response: schema shape, business rules (no "N/A" owners), range constraints | PropertyRecord validators |
| 5. Route | Router reads the weakest field's confidence and picks a lane: auto_approve (>=80), human_review (50-79), reject (<50) | Pure function in router.py |

Each step writes a `StepTrace` record. Failed steps become structured failure records, not crashes.

## Why three doors

The same orchestrator can be reached three ways because the audience is different:

- **FastAPI** — for developers writing code. Predictable contracts, OpenAPI docs, HTTP clients. Used by TMS integrations, batch jobs, internal services.
- **MCP server** — for AI agents that pick tools at runtime based on plain-English descriptions. Used by Claude Code, Claude Desktop, future PropLogix internal agents that compose multi-step workflows.
- **Streamlit dashboard** — for humans watching the system. Live job feed, confidence trends, cost tracking, per-county breakdown.

Same kitchen, three service windows.

## Per-county adapter pattern

Every county has a small file in `src/proplogix/adapters/` implementing the abstract `Adapter` class. The shared pipeline never imports adapters directly; it uses the `ADAPTER_REGISTRY` to look one up by `county_code`.

Adding a new county is one file. The pipeline, orchestrator, validation, routing, observability — none of it changes. See `docs/ADDING_A_COUNTY.md`.

## Observability

Every meaningful event in the system emits a structured log via `structlog`. Every job writes an `ExtractionJob` record to SQLite (Postgres in production) containing:

- Per-step trace with timing, success, errors
- Token usage and cost per Claude call
- Confidence scores per field and reasoning
- Final disposition and routing reason

The Streamlit dashboard reads this same table. The MCP `list_jobs` and `get_job` tools read this same table. There's exactly one source of truth.

## Evaluation

The eval harness in `tests/evals/` runs the full pipeline against a small golden set (10-20 verified properties with known correct outputs). Scoring per field:

- Exact match for IDs and numbers
- Range checks for assessed values
- LLM-as-judge for fuzzy fields like legal descriptions

A calibration report bucketizes stated confidence vs actual accuracy. When the model says 90, is it right 90% of the time? Without calibration, confidence scores are lies. With it, you can trust them as routing signals.

Run nightly on schedule and on every prompt change.

## Operational safety

Wrapping every run, three time zones of guardrails:

- **Before scrape:** robots.txt check, ToS verification, honest User-Agent, per-county rate limiting, exponential backoff on transient failures
- **During extract:** token budget per job, time budget per job, retry budget per job, scraped HTML treated as untrusted (prompt injection defense), narrow Claude tool surface, schema enforced
- **After run:** daily cost cap with alerts, no PII in logs by default, secrets via environment variables only, audit trail of every action

These aren't pipeline steps. They're constraints on every step.

## Tech stack

| Concern | Choice | Why |
|---------|--------|-----|
| Web framework | FastAPI | Type-driven validation, async-native, auto-docs |
| Data validation | Pydantic v2 | Single source of truth across layers |
| Scraping | Playwright | JS-rendered sites; auto-wait beats manual sleeps |
| LLM | Claude (Sonnet 4.5) via official SDK | Tool use guarantees structured output; team certified in Anthropic stack |
| Agent protocol | MCP | Standard tool-call interface for any AI client |
| Observability | structlog + SQLite | Structured logs queryable as data |
| Dashboard | Streamlit | Right tool for fast Python dashboards on top of an existing store |
| Testing | pytest + mypy strict | Type checks at edit time, behavior tests in CI |
| CI/CD | (Azure DevOps in production) | Standard pipeline: lint, type-check, test, build, deploy |

## What's intentionally out of scope

For this demo:

- Real production auth (basic API key dependency only)
- Real horizontal scaling (single-process is fine)
- More than two county adapters (pattern is proven with two)
- A custom-designed dashboard UI (Streamlit is sufficient)
- Migrations and zero-downtime deploys (assumed for production)

In a production rollout these are the next obvious investments: a real auth surface, queueing for batched extractions, per-county eval sets, and per-customer rate limits.
