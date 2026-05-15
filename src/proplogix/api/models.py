"""Request and response models for the FastAPI gateway."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from proplogix.pipeline.models import Disposition, PropertyRecord, RouteDecision


class ExtractRequest(BaseModel):
    """POST /extract input."""

    model_config = ConfigDict(extra="forbid")

    address: str = Field(
        min_length=5,
        max_length=500,
        description="Full property address",
    )
    county_code: str = Field(
        min_length=2,
        max_length=50,
        description="County identifier, e.g. 'sarasota_fl' or 'miami_dade_fl'",
    )


class JobStatus(BaseModel):
    """GET /jobs/{job_id} response."""

    model_config = ConfigDict(extra="forbid")

    job_id: str
    address: str
    county_code: str
    started_at: datetime
    completed_at: datetime | None
    disposition: Disposition | None
    result: PropertyRecord | None
    route_decision: RouteDecision | None
    total_cost_usd: float
    total_tokens: int


class JobListItem(BaseModel):
    """One row in the GET /jobs list response."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    job_id: str
    address: str
    county_code: str
    started_at: datetime
    disposition: Disposition | None
    weakest_confidence: float | None
    total_cost_usd: float


class JobListResponse(BaseModel):
    """GET /jobs list response with pagination."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    items: list[JobListItem]
    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)


class CountyInfo(BaseModel):
    """One entry in GET /counties."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    code: str
    display_name: str
    state: str = Field(min_length=2, max_length=2)
    enabled: bool


class MetricsResponse(BaseModel):
    """GET /metrics aggregates over a time window."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    window_hours: int = Field(ge=1, le=720)
    total_jobs: int = Field(ge=0)
    success_rate: float = Field(ge=0, le=1)
    avg_confidence: float = Field(ge=0, le=100)
    total_cost_usd: float = Field(ge=0)
    by_disposition: dict[str, int]
    by_county: dict[str, int]


class HealthResponse(BaseModel):
    """GET /health output."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    status: Literal["ok", "degraded", "down"]
    version: str
    uptime_seconds: float = Field(ge=0)


class ErrorResponse(BaseModel):
    """Standard error envelope for non-2xx responses."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    error: str
    detail: str | None = None
    job_id: str | None = None
