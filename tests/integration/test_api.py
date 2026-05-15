"""Integration tests for the FastAPI gateway."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from proplogix.api.main import app
from proplogix.pipeline.models import (
    Disposition,
    ExtractionJob,
    FieldExtraction,
    PropertyRecord,
    RouteDecision,
)

client = TestClient(app)


def _field(
    value: str | float | None = "test",
    confidence: float = 90.0,
    reason: str = "Clearly visible",
) -> FieldExtraction:
    return FieldExtraction(value=value, confidence=confidence, reason=reason)


def _record() -> PropertyRecord:
    return PropertyRecord(
        owner=_field("John Smith"),
        property_address=_field("123 Main St"),
        parcel_id=_field("0001-00-0001"),
        assessed_value=_field(250000.0),
        legal_description=_field("LOT 1 BLK A"),
    )


def _job(
    job_id: str = "test-job-001",
    disposition: Disposition = Disposition.AUTO_APPROVE,
) -> ExtractionJob:
    record = _record()
    return ExtractionJob(
        job_id=job_id,
        address="123 Main St",
        county_code="sarasota_fl",
        started_at=datetime.now(UTC),
        completed_at=datetime.now(UTC),
        disposition=disposition,
        result=record,
        route_decision=RouteDecision(
            disposition=disposition,
            weakest_confidence=90.0,
            weakest_field="owner",
            reason="All fields high confidence",
        ),
        total_cost_usd=0.005,
        total_tokens=700,
    )


@pytest.mark.integration
def test_health_returns_200() -> None:
    """Health endpoint requires no auth and returns ok."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "version" in data
    assert "uptime_seconds" in data


@pytest.mark.integration
def test_extract_with_valid_request() -> None:
    """POST /extract with mocked orchestrator returns 200 with JobStatus."""
    mock_job = _job()
    with patch(
        "proplogix.api.routes.orchestrator.run",
        AsyncMock(return_value=mock_job),
    ):
        response = client.post(
            "/extract",
            json={"address": "123 Main St, Sarasota, FL", "county_code": "sarasota_fl"},
        )
    assert response.status_code == 200
    data = response.json()
    assert data["job_id"] == "test-job-001"
    assert data["disposition"] == "auto_approve"
    assert data["result"] is not None


@pytest.mark.integration
def test_extract_missing_fields_returns_422() -> None:
    """POST /extract with missing required fields returns 422."""
    response = client.post("/extract", json={})
    assert response.status_code == 422


@pytest.mark.integration
def test_extract_invalid_county_returns_failed() -> None:
    """POST /extract with invalid county still returns 200 but FAILED disposition."""
    failed_job = ExtractionJob(
        job_id="fail-001",
        address="123 Main St",
        county_code="nonexistent",
        started_at=datetime.now(UTC),
        completed_at=datetime.now(UTC),
        disposition=Disposition.FAILED,
    )
    with patch(
        "proplogix.api.routes.orchestrator.run",
        AsyncMock(return_value=failed_job),
    ):
        response = client.post(
            "/extract",
            json={"address": "123 Main St, Somewhere", "county_code": "nonexistent"},
        )
    assert response.status_code == 200
    assert response.json()["disposition"] == "failed"


@pytest.mark.integration
def test_get_job_not_found() -> None:
    """/jobs/{id} returns 404 for unknown job."""
    with patch("proplogix.api.routes.get_job", AsyncMock(return_value=None)):
        response = client.get("/jobs/nonexistent")
    assert response.status_code == 404


@pytest.mark.integration
def test_get_job_found() -> None:
    """/jobs/{id} returns 200 with job data."""
    mock_job = _job()
    with patch("proplogix.api.routes.get_job", AsyncMock(return_value=mock_job)):
        response = client.get("/jobs/test-job-001")
    assert response.status_code == 200
    assert response.json()["job_id"] == "test-job-001"


@pytest.mark.integration
def test_list_jobs_with_pagination() -> None:
    """/jobs returns paginated list."""
    jobs = [_job(f"job-{i:03d}") for i in range(3)]
    with patch(
        "proplogix.api.routes.store_list_jobs",
        AsyncMock(return_value=(jobs, 3)),
    ):
        response = client.get("/jobs?limit=10&offset=0")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3
    assert len(data["items"]) == 3


@pytest.mark.integration
def test_counties_returns_adapter_list() -> None:
    """/counties returns the registered adapters."""
    response = client.get("/counties")
    assert response.status_code == 200
    data = response.json()
    codes = {c["code"] for c in data}
    assert "sarasota_fl" in codes
    assert "miami_dade_fl" in codes


@pytest.mark.integration
def test_metrics_returns_aggregates() -> None:
    """/metrics returns metrics dict."""
    mock_metrics: dict[str, object] = {
        "window_hours": 24,
        "total_jobs": 10,
        "success_rate": 0.8,
        "avg_confidence": 85.0,
        "total_cost_usd": 0.5,
        "by_disposition": {"auto_approve": 8, "human_review": 2},
        "by_county": {"sarasota_fl": 10},
    }
    with patch(
        "proplogix.api.routes.store_metrics",
        AsyncMock(return_value=mock_metrics),
    ):
        response = client.get("/metrics")
    assert response.status_code == 200
    data = response.json()
    assert data["total_jobs"] == 10
    assert data["success_rate"] == 0.8
