"""Unit tests for Pydantic models."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from proplogix.api.models import ExtractRequest, MetricsResponse
from proplogix.pipeline.models import (
    Disposition,
    ExtractionJob,
    FieldExtraction,
    PropertyRecord,
    RouteDecision,
    ScrapeResult,
    ValidationResult,
)


def _field(
    value: str | float | None = "test value",
    confidence: float = 90.0,
    reason: str = "Clearly visible on page",
) -> FieldExtraction:
    """Helper to build a valid FieldExtraction."""
    return FieldExtraction(value=value, confidence=confidence, reason=reason)


def _record(**overrides: FieldExtraction) -> PropertyRecord:
    """Helper to build a valid PropertyRecord with optional field overrides."""
    defaults: dict[str, FieldExtraction] = {
        "owner": _field("John Smith"),
        "property_address": _field("123 Main St"),
        "parcel_id": _field("0001-00-0001"),
        "assessed_value": _field(250000.0),
        "legal_description": _field("LOT 1 BLK A"),
    }
    defaults.update(overrides)
    return PropertyRecord(**defaults)


# --- FieldExtraction ---


@pytest.mark.unit
def test_field_extraction_valid() -> None:
    fe = _field("John Smith", 95.0, "Name clearly shown in header")
    assert fe.value == "John Smith"
    assert fe.confidence == 95.0


@pytest.mark.unit
def test_field_extraction_rejects_confidence_above_100() -> None:
    with pytest.raises(ValidationError):
        FieldExtraction(value="John Smith", confidence=150, reason="test")


@pytest.mark.unit
def test_field_extraction_rejects_confidence_below_0() -> None:
    with pytest.raises(ValidationError):
        FieldExtraction(value="John Smith", confidence=-5, reason="test")


@pytest.mark.unit
def test_field_extraction_rejects_empty_reason() -> None:
    with pytest.raises(ValidationError):
        FieldExtraction(value="John Smith", confidence=90, reason="")


@pytest.mark.unit
def test_field_extraction_rejects_extra_fields() -> None:
    with pytest.raises(ValidationError):
        FieldExtraction(value="x", confidence=50, reason="ok", bonus="nope")


# --- PropertyRecord ---


@pytest.mark.unit
def test_property_record_rejects_placeholder_owner_na() -> None:
    with pytest.raises(ValidationError, match="placeholder"):
        _record(owner=_field("N/A"))


@pytest.mark.unit
def test_property_record_rejects_placeholder_owner_unknown() -> None:
    with pytest.raises(ValidationError, match="placeholder"):
        _record(owner=_field("Unknown"))


@pytest.mark.unit
def test_property_record_weakest_confidence() -> None:
    rec = _record(parcel_id=_field("0001", confidence=20.0, reason="Fuzzy OCR"))
    conf, name = rec.weakest_confidence()
    assert conf == 20.0
    assert name == "parcel_id"


# --- ScrapeResult ---


@pytest.mark.unit
def test_scrape_result_rejects_negative_bytes() -> None:
    with pytest.raises(ValidationError):
        ScrapeResult(
            county_code="sarasota_fl",
            source_url="https://example.com/property",
            raw_html="<html></html>",
            bytes_size=-1,
            duration_ms=100,
            fetched_at=datetime.now(UTC),
        )


@pytest.mark.unit
def test_scrape_result_rejects_short_url() -> None:
    with pytest.raises(ValidationError):
        ScrapeResult(
            county_code="sarasota_fl",
            source_url="http://x",
            raw_html="<html></html>",
            bytes_size=100,
            duration_ms=100,
            fetched_at=datetime.now(UTC),
        )


# --- ValidationResult ---


@pytest.mark.unit
def test_validation_result_rejects_passed_without_record() -> None:
    with pytest.raises(ValidationError, match="passed validation must include a record"):
        ValidationResult(passed=True, failure_reason=None)


@pytest.mark.unit
def test_validation_result_rejects_failed_without_reason() -> None:
    with pytest.raises(ValidationError, match="failed validation must include a failure_reason"):
        ValidationResult(passed=False)


@pytest.mark.unit
def test_validation_result_valid_passed() -> None:
    vr = ValidationResult(passed=True, record=_record())
    assert vr.passed is True
    assert vr.record is not None


@pytest.mark.unit
def test_validation_result_valid_failed() -> None:
    vr = ValidationResult(passed=False, failure_reason="Schema mismatch")
    assert vr.passed is False
    assert vr.failure_reason == "Schema mismatch"


# --- RouteDecision ---


@pytest.mark.unit
def test_route_decision_enforces_all_fields() -> None:
    with pytest.raises(ValidationError):
        RouteDecision(disposition=Disposition.AUTO_APPROVE)  # type: ignore[call-arg]


@pytest.mark.unit
def test_route_decision_valid() -> None:
    rd = RouteDecision(
        disposition=Disposition.AUTO_APPROVE,
        weakest_confidence=85.0,
        weakest_field="owner",
        reason="All fields above threshold",
    )
    assert rd.disposition == Disposition.AUTO_APPROVE


# --- ExtractionJob ---


@pytest.mark.unit
def test_extraction_job_rejects_whitespace_job_id() -> None:
    with pytest.raises(ValidationError, match="whitespace"):
        ExtractionJob(
            job_id="bad id",
            address="123 Main St",
            county_code="sarasota_fl",
            started_at=datetime.now(UTC),
        )


@pytest.mark.unit
def test_extraction_job_valid() -> None:
    job = ExtractionJob(
        job_id="job-001",
        address="123 Main St",
        county_code="sarasota_fl",
        started_at=datetime.now(UTC),
    )
    assert job.job_id == "job-001"
    assert job.total_cost_usd == 0.0


# --- ExtractRequest ---


@pytest.mark.unit
def test_extract_request_rejects_short_address() -> None:
    with pytest.raises(ValidationError):
        ExtractRequest(address="Hi", county_code="sarasota_fl")


@pytest.mark.unit
def test_extract_request_rejects_extra_fields() -> None:
    with pytest.raises(ValidationError):
        ExtractRequest(address="123 Main St, City", county_code="sarasota_fl", extra="nope")


# --- MetricsResponse ---


@pytest.mark.unit
def test_metrics_response_rejects_success_rate_above_1() -> None:
    with pytest.raises(ValidationError):
        MetricsResponse(
            window_hours=24,
            total_jobs=10,
            success_rate=1.5,
            avg_confidence=80.0,
            total_cost_usd=5.0,
            by_disposition={"auto_approve": 8},
            by_county={"sarasota_fl": 10},
        )
