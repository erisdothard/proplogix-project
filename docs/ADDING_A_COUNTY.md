# Adding a new county

This document explains how to add support for a new county property appraiser site.

The whole point of the adapter pattern is that adding a county is **one file in `src/proplogix/adapters/`** plus **one entry in the adapter registry**. Nothing else changes — no pipeline updates, no orchestrator changes, no API or MCP changes.

## Step 1: Create the adapter file

Copy `src/proplogix/adapters/sarasota.py` as a starting point. Rename the class and the file. Example for Hillsborough County, FL:

```python
# src/proplogix/adapters/hillsborough_fl.py
"""Hillsborough County, FL property appraiser adapter."""
from __future__ import annotations

import time
from datetime import UTC, datetime

import httpx
import structlog
from aiolimiter import AsyncLimiter
from playwright.async_api import (
    Browser, BrowserContext, Page,
    TimeoutError as PlaywrightTimeoutError,
    async_playwright,
)
from tenacity import (
    AsyncRetrying, retry_if_exception_type,
    stop_after_attempt, wait_exponential,
)

from proplogix.adapters.base import Adapter
from proplogix.adapters.sarasota import (
    RobotsTxtDisallowedError, ScrapeFailedError, USER_AGENT,
)
from proplogix.config import settings
from proplogix.pipeline.models import ScrapeResult

logger = structlog.get_logger(__name__)


class HillsboroughAdapter(Adapter):
    county_code = "hillsborough_fl"
    display_name = "Hillsborough County"
    state = "FL"
    base_url = "https://www.hcpafl.org"

    # ... follow the Sarasota implementation ...
```

The three things you need to find for the new site:

1. **Search URL** — where the form lives
2. **Address input selector** — the CSS selector for the address field
3. **Submit selector** — the CSS selector for the search button

Use browser dev tools to inspect the page. Test interactively in `playwright codegen` if helpful.

## Step 2: Register the adapter

Add it to the registry in `src/proplogix/adapters/__init__.py`:

```python
from proplogix.adapters.hillsborough_fl import HillsboroughAdapter

ADAPTER_REGISTRY: dict[str, type[Adapter]] = {
    "sarasota_fl": SarasotaAdapter,
    "miami_dade_fl": MiamiDadeAdapter,
    "hillsborough_fl": HillsboroughAdapter,  # new
}
```

## Step 3: Verify robots.txt

Run a quick check to confirm scraping is allowed:

```python
import asyncio
from proplogix.adapters.hillsborough_fl import HillsboroughAdapter

asyncio.run(HillsboroughAdapter().check_robots_txt())
```

If it returns False, stop. Don't scrape sites that disallow it.

## Step 4: Write unit tests

Copy `tests/unit/test_sarasota_adapter.py`, rename the test functions, and update the URLs in the mock responses. Tests should not hit the network.

## Step 5: Add an eval case

In `tests/evals/cases/`, add a JSON case file with a known property in the new county. Use public/commercial properties so the ground truth is stable.

```json
{
  "case_id": "hillsborough_001",
  "input": {
    "address": "601 E Kennedy Blvd, Tampa, FL 33602",
    "county_code": "hillsborough_fl"
  },
  "expected": {
    "owner": "HILLSBOROUGH COUNTY",
    "parcel_id_pattern": "^.+$",
    "assessed_value_min": 1000000,
    "assessed_value_max": 1000000000,
    "legal_description_keywords": ["TAMPA"]
  }
}
```

## Step 6: Run the full test suite

```bash
mypy src/
ruff check src/ tests/
pytest tests/unit/ tests/integration/ -v
pytest tests/evals/ -v -m eval -s
```

The new adapter should pass unit tests immediately. The eval may need ground truth tuning after the first real run.

## Step 7: Test end to end

```bash
uvicorn proplogix.api.main:app --reload

curl -X POST http://localhost:8000/extract \
  -H "Content-Type: application/json" \
  -d '{
    "address": "601 E Kennedy Blvd, Tampa, FL 33602",
    "county_code": "hillsborough_fl"
  }'
```

Check the response, the structured logs, and the dashboard. Confirm the trace store recorded the job correctly.

## What you didn't have to change

- Pipeline orchestrator
- Claude extractor
- Pydantic models
- FastAPI routes
- MCP server tools
- Streamlit dashboard
- Trace store schema
- Eval harness logic

That's the value of the adapter pattern. New county, one file, zero touches to the shared code.
