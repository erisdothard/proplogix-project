"""FastAPI route handlers — thin wrappers around the orchestrator and trace store."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException, Query, status

from proplogix.adapters import ADAPTER_REGISTRY
from proplogix.api.dependencies import require_api_key
from proplogix.api.models import (
    CountyInfo,
    ErrorResponse,
    ExtractRequest,
    HealthResponse,
    JobListItem,
    JobListResponse,
    JobStatus,
    MetricsResponse,
)
from proplogix.observability.store import (
    get_job,
)
from proplogix.observability.store import (
    list_jobs as store_list_jobs,
)
from proplogix.observability.store import (
    metrics as store_metrics,
)
from proplogix.pipeline import orchestrator
from proplogix.pipeline.models import Disposition

router = APIRouter()


# Track process start time for /health uptime
_START_TIME = time.monotonic()


@router.post(
    "/extract",
    response_model=JobStatus,
    status_code=status.HTTP_200_OK,
    responses={401: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
async def extract(
    request: ExtractRequest,
    _api_key: str = Depends(require_api_key),
) -> JobStatus:
    """Run a full extraction pipeline for the given address and county."""
    job = await orchestrator.run(
        address=request.address,
        county_code=request.county_code,
    )
    return JobStatus(
        job_id=job.job_id,
        address=job.address,
        county_code=job.county_code,
        started_at=job.started_at,
        completed_at=job.completed_at,
        disposition=job.disposition,
        result=job.result,
        route_decision=job.route_decision,
        total_cost_usd=job.total_cost_usd,
        total_tokens=job.total_tokens,
    )


@router.get(
    "/jobs/{job_id}",
    response_model=JobStatus,
    responses={404: {"model": ErrorResponse}},
)
async def get_job_status(
    job_id: str,
    _api_key: str = Depends(require_api_key),
) -> JobStatus:
    """Look up a specific job by ID."""
    job = await get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job {job_id!r} not found",
        )
    return JobStatus(
        job_id=job.job_id,
        address=job.address,
        county_code=job.county_code,
        started_at=job.started_at,
        completed_at=job.completed_at,
        disposition=job.disposition,
        result=job.result,
        route_decision=job.route_decision,
        total_cost_usd=job.total_cost_usd,
        total_tokens=job.total_tokens,
    )


@router.get("/jobs", response_model=JobListResponse)
async def list_jobs(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    county_code: str | None = Query(default=None),
    disposition: Disposition | None = Query(default=None),  # noqa: B008
    _api_key: str = Depends(require_api_key),
) -> JobListResponse:
    """List recent jobs ordered by start time descending."""
    items, total = await store_list_jobs(
        limit=limit,
        offset=offset,
        county_code=county_code,
        disposition=disposition,
    )
    return JobListResponse(
        items=[
            JobListItem(
                job_id=j.job_id,
                address=j.address,
                county_code=j.county_code,
                started_at=j.started_at,
                disposition=j.disposition,
                weakest_confidence=(
                    j.route_decision.weakest_confidence if j.route_decision is not None else None
                ),
                total_cost_usd=j.total_cost_usd,
            )
            for j in items
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/counties", response_model=list[CountyInfo])
async def list_counties(
    _api_key: str = Depends(require_api_key),
) -> list[CountyInfo]:
    """List all available county adapters."""
    counties = []
    for code, cls in ADAPTER_REGISTRY.items():
        counties.append(
            CountyInfo(
                code=code,
                display_name=cls.display_name,
                state=cls.state,
                enabled=True,
            )
        )
    return counties


@router.get("/metrics", response_model=MetricsResponse)
async def get_metrics(
    window_hours: int = Query(default=24, ge=1, le=720),
    _api_key: str = Depends(require_api_key),
) -> MetricsResponse:
    """Aggregate metrics over a time window."""
    data = await store_metrics(window_hours=window_hours)
    return MetricsResponse(
        window_hours=int(data["window_hours"]),  # type: ignore[call-overload]
        total_jobs=int(data["total_jobs"]),  # type: ignore[call-overload]
        success_rate=float(data["success_rate"]),  # type: ignore[arg-type]
        avg_confidence=float(data["avg_confidence"]),  # type: ignore[arg-type]
        total_cost_usd=float(data["total_cost_usd"]),  # type: ignore[arg-type]
        by_disposition=data["by_disposition"],  # type: ignore[arg-type]
        by_county=data["by_county"],  # type: ignore[arg-type]
    )


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Liveness check — no auth required, used by load balancers."""
    return HealthResponse(
        status="ok",
        version="0.1.0",
        uptime_seconds=time.monotonic() - _START_TIME,
    )
