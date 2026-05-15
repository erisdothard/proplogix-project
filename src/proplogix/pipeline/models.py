"""Domain models for the extraction pipeline.

Every typed object that flows between pipeline steps is defined here.
These models are the single source of truth: the same shapes drive
Claude tool definitions, internal validation, the trace store, and
API responses.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Disposition(StrEnum):
    """Final routing decision for a job."""

    AUTO_APPROVE = "auto_approve"
    HUMAN_REVIEW = "human_review"
    REJECT = "reject"
    FAILED = "failed"


class FieldExtraction(BaseModel):
    """A single extracted field with its confidence and reasoning."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    value: str | float | None = Field(
        description="The extracted value, or null if not found",
    )
    confidence: float = Field(
        ge=0,
        le=100,
        description="Model's self-rated confidence on this field, 0-100",
    )
    reason: str = Field(
        min_length=1,
        max_length=500,
        description="Plain-English explanation of why this confidence was assigned",
    )


class PropertyRecord(BaseModel):
    """The extracted property data from a county appraiser page.

    Each field carries its own confidence and reasoning. The router
    decides disposition based on the weakest field's confidence.
    """

    model_config = ConfigDict(extra="forbid")

    owner: FieldExtraction
    property_address: FieldExtraction
    parcel_id: FieldExtraction
    assessed_value: FieldExtraction
    legal_description: FieldExtraction

    @model_validator(mode="after")
    def check_owner_not_placeholder(self) -> PropertyRecord:
        """Reject obvious garbage values in the owner field."""
        if isinstance(self.owner.value, str):
            placeholder_terms = {"n/a", "unknown", "error", "null", "none", ""}
            if self.owner.value.strip().lower() in placeholder_terms:
                raise ValueError(
                    f"owner field is a placeholder value: {self.owner.value!r}",
                )
        return self

    def weakest_confidence(self) -> tuple[float, str]:
        """Return (confidence, field_name) of the lowest-confidence field."""
        fields: dict[str, FieldExtraction] = {
            "owner": self.owner,
            "property_address": self.property_address,
            "parcel_id": self.parcel_id,
            "assessed_value": self.assessed_value,
            "legal_description": self.legal_description,
        }
        weakest_name, weakest_field = min(
            fields.items(),
            key=lambda kv: kv[1].confidence,
        )
        return weakest_field.confidence, weakest_name


class ScrapeResult(BaseModel):
    """Raw output from a county adapter's Playwright run."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    county_code: str = Field(min_length=2, max_length=50)
    source_url: str = Field(min_length=10, max_length=2000)
    raw_html: str
    bytes_size: int = Field(ge=0)
    duration_ms: int = Field(ge=0)
    fetched_at: datetime


class ValidationResult(BaseModel):
    """Outcome of validating Claude's response."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    passed: bool
    failure_reason: str | None = Field(default=None, max_length=1000)
    record: PropertyRecord | None = None

    @model_validator(mode="after")
    def consistency_check(self) -> ValidationResult:
        """Failed validations must have a reason; passed validations must have a record."""
        if self.passed and self.record is None:
            raise ValueError("passed validation must include a record")
        if not self.passed and self.failure_reason is None:
            raise ValueError("failed validation must include a failure_reason")
        return self


class RouteDecision(BaseModel):
    """The router's disposition for a job, with reasoning."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    disposition: Disposition
    weakest_confidence: float = Field(ge=0, le=100)
    weakest_field: str = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=1, max_length=500)


class StepName(StrEnum):
    """Named pipeline steps for trace records."""

    SCRAPE = "scrape"
    EXTRACT = "extract"
    VALIDATE = "validate"
    ROUTE = "route"


class StepTrace(BaseModel):
    """One step's record inside a job's trace."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    step: StepName
    started_at: datetime
    duration_ms: int = Field(ge=0)
    success: bool
    error: str | None = Field(default=None, max_length=2000)
    tokens_in: int | None = Field(default=None, ge=0)
    tokens_out: int | None = Field(default=None, ge=0)
    cost_usd: float | None = Field(default=None, ge=0)


class ExtractionJob(BaseModel):
    """Full record of one extraction job, written to the trace store."""

    model_config = ConfigDict(extra="forbid")

    job_id: str = Field(min_length=1, max_length=64)
    address: str = Field(min_length=1, max_length=500)
    county_code: str = Field(min_length=2, max_length=50)
    started_at: datetime
    completed_at: datetime | None = None
    steps: list[StepTrace] = Field(default_factory=list)
    result: PropertyRecord | None = None
    route_decision: RouteDecision | None = None
    disposition: Disposition | None = None
    total_cost_usd: float = Field(default=0.0, ge=0)
    total_tokens: int = Field(default=0, ge=0)

    @field_validator("job_id")
    @classmethod
    def job_id_format(cls, v: str) -> str:
        """Job IDs should be URL-safe and not contain whitespace."""
        if any(c.isspace() for c in v):
            raise ValueError("job_id cannot contain whitespace")
        return v
