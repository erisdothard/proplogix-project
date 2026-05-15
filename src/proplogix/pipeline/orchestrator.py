"""The orchestrator: runs the full agentic pipeline for one extraction job.

Sequence:
    1. Pick the right adapter for the county
    2. Scrape with Playwright (rate-limited, retried, robots-checked)
    3. Extract with Claude tool use (validated against PropertyRecord)
    4. Route based on the weakest field's confidence
    5. Emit structured trace records at every step
"""

from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime

import structlog
from pydantic import ValidationError

from proplogix.adapters import get_adapter
from proplogix.adapters.sarasota import (
    RobotsTxtDisallowedError,
    ScrapeFailedError,
)
from proplogix.observability.store import save_job
from proplogix.pipeline.extractor import extract_property
from proplogix.pipeline.models import (
    Disposition,
    ExtractionJob,
    StepName,
    StepTrace,
)
from proplogix.pipeline.router import route

logger = structlog.get_logger(__name__)


def _new_job_id() -> str:
    """Generate a URL-safe job ID."""
    return uuid.uuid4().hex[:16]


async def run(address: str, county_code: str) -> ExtractionJob:
    """Run the full extraction pipeline for one address.

    Always returns an ExtractionJob — never raises. Failures are captured
    in the steps list and reflected in the disposition (FAILED).

    Args:
        address: Property address to extract.
        county_code: County identifier (e.g., 'sarasota_fl').

    Returns:
        ExtractionJob with steps, result (if any), route_decision (if any),
        disposition, and aggregated cost/token totals.
    """
    job_id = _new_job_id()
    started_at = datetime.now(UTC)
    log = logger.bind(job_id=job_id, address=address, county=county_code)
    log.info("job_start")

    job = ExtractionJob(
        job_id=job_id,
        address=address,
        county_code=county_code,
        started_at=started_at,
    )

    # ---- Step 1: Scrape ----
    scrape_started = datetime.now(UTC)
    scrape_t0 = time.monotonic()
    try:
        adapter = get_adapter(county_code)
        scrape_result = await adapter.scrape(address)
        scrape_duration_ms = int((time.monotonic() - scrape_t0) * 1000)
        job.steps.append(
            StepTrace(
                step=StepName.SCRAPE,
                started_at=scrape_started,
                duration_ms=scrape_duration_ms,
                success=True,
                error=None,
            )
        )
        log.info("scrape_step_complete", duration_ms=scrape_duration_ms)
    except (RobotsTxtDisallowedError, ScrapeFailedError, ValueError) as exc:
        scrape_duration_ms = int((time.monotonic() - scrape_t0) * 1000)
        log.error("scrape_step_failed", error=str(exc), error_type=type(exc).__name__)
        job.steps.append(
            StepTrace(
                step=StepName.SCRAPE,
                started_at=scrape_started,
                duration_ms=scrape_duration_ms,
                success=False,
                error=f"{type(exc).__name__}: {exc}",
            )
        )
        job.disposition = Disposition.FAILED
        job.completed_at = datetime.now(UTC)
        await save_job(job)
        return job

    # ---- Step 2: Extract (Claude tool use) ----
    extract_started = datetime.now(UTC)
    extract_t0 = time.monotonic()
    try:
        extraction = await extract_property(scrape_result)
        extract_duration_ms = int((time.monotonic() - extract_t0) * 1000)
        job.steps.append(
            StepTrace(
                step=StepName.EXTRACT,
                started_at=extract_started,
                duration_ms=extract_duration_ms,
                success=True,
                error=None,
                tokens_in=extraction.tokens_in,
                tokens_out=extraction.tokens_out,
                cost_usd=extraction.cost_usd,
            )
        )
        job.total_cost_usd += extraction.cost_usd
        job.total_tokens += extraction.tokens_in + extraction.tokens_out
        log.info(
            "extract_step_complete",
            duration_ms=extract_duration_ms,
            cost_usd=round(extraction.cost_usd, 6),
        )
    except (ValueError, ValidationError) as exc:
        extract_duration_ms = int((time.monotonic() - extract_t0) * 1000)
        log.error("extract_step_failed", error=str(exc))
        job.steps.append(
            StepTrace(
                step=StepName.EXTRACT,
                started_at=extract_started,
                duration_ms=extract_duration_ms,
                success=False,
                error=f"{type(exc).__name__}: {exc}",
            )
        )
        job.disposition = Disposition.FAILED
        job.completed_at = datetime.now(UTC)
        await save_job(job)
        return job

    # ---- Step 3: Validate (already done by Pydantic in extract; record success) ----
    validate_started = datetime.now(UTC)
    validate_t0 = time.monotonic()
    job.result = extraction.record
    validate_duration_ms = int((time.monotonic() - validate_t0) * 1000)
    job.steps.append(
        StepTrace(
            step=StepName.VALIDATE,
            started_at=validate_started,
            duration_ms=validate_duration_ms,
            success=True,
            error=None,
        )
    )
    log.info("validate_step_complete")

    # ---- Step 4: Route ----
    route_started = datetime.now(UTC)
    route_t0 = time.monotonic()
    decision = route(extraction.record)
    route_duration_ms = int((time.monotonic() - route_t0) * 1000)
    job.route_decision = decision
    job.disposition = decision.disposition
    job.steps.append(
        StepTrace(
            step=StepName.ROUTE,
            started_at=route_started,
            duration_ms=route_duration_ms,
            success=True,
            error=None,
        )
    )
    log.info(
        "route_step_complete",
        disposition=decision.disposition.value,
        weakest_field=decision.weakest_field,
        weakest_confidence=decision.weakest_confidence,
    )

    # ---- Done: persist trace ----
    job.completed_at = datetime.now(UTC)
    await save_job(job)
    log.info(
        "job_complete",
        disposition=decision.disposition.value,
        total_cost_usd=round(job.total_cost_usd, 6),
        total_tokens=job.total_tokens,
    )

    return job
