"""Unit tests for the orchestrator (all dependencies mocked)."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest

from proplogix.adapters.sarasota import ScrapeFailedError
from proplogix.pipeline.extractor import ExtractionResult
from proplogix.pipeline.models import (
    Disposition,
    FieldExtraction,
    PropertyRecord,
    ScrapeResult,
    StepName,
)
from proplogix.pipeline.orchestrator import run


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


def _scrape_result() -> ScrapeResult:
    return ScrapeResult(
        county_code="sarasota_fl",
        source_url="https://www.sc-pa.com/search?q=123+Main+St",
        raw_html="<html><body>Property data</body></html>",
        bytes_size=42,
        duration_ms=500,
        fetched_at=datetime.now(UTC),
    )


def _extraction_result() -> ExtractionResult:
    return ExtractionResult(
        record=_record(),
        tokens_in=500,
        tokens_out=200,
        cost_usd=0.005,
    )


@pytest.mark.unit
async def test_happy_path_auto_approve() -> None:
    """Full pipeline succeeds: 4 steps, AUTO_APPROVE disposition."""
    mock_adapter = AsyncMock()
    mock_adapter.scrape = AsyncMock(return_value=_scrape_result())

    with (
        patch("proplogix.pipeline.orchestrator.get_adapter", return_value=mock_adapter),
        patch(
            "proplogix.pipeline.orchestrator.extract_property",
            AsyncMock(return_value=_extraction_result()),
        ),
        patch("proplogix.pipeline.orchestrator.save_job", AsyncMock()),
    ):
        job = await run("123 Main St", "sarasota_fl")

    assert job.disposition == Disposition.AUTO_APPROVE
    assert len(job.steps) == 4
    assert job.steps[0].step == StepName.SCRAPE
    assert job.steps[0].success is True
    assert job.steps[1].step == StepName.EXTRACT
    assert job.steps[1].success is True
    assert job.steps[2].step == StepName.VALIDATE
    assert job.steps[2].success is True
    assert job.steps[3].step == StepName.ROUTE
    assert job.steps[3].success is True
    assert job.result is not None
    assert job.route_decision is not None
    assert job.total_cost_usd > 0
    assert job.total_tokens > 0
    assert job.completed_at is not None


@pytest.mark.unit
async def test_scrape_failure_returns_failed_job() -> None:
    """Adapter raises ScrapeFailedError -> FAILED job with 1 step."""
    mock_adapter = AsyncMock()
    mock_adapter.scrape = AsyncMock(side_effect=ScrapeFailedError("timeout"))

    with (
        patch("proplogix.pipeline.orchestrator.get_adapter", return_value=mock_adapter),
        patch("proplogix.pipeline.orchestrator.save_job", AsyncMock()),
    ):
        job = await run("123 Main St", "sarasota_fl")

    assert job.disposition == Disposition.FAILED
    assert len(job.steps) == 1
    assert job.steps[0].step == StepName.SCRAPE
    assert job.steps[0].success is False
    assert "ScrapeFailedError" in (job.steps[0].error or "")
    assert job.completed_at is not None


@pytest.mark.unit
async def test_extract_failure_returns_failed_job() -> None:
    """Extractor raises ValueError -> FAILED job with 2 steps."""
    mock_adapter = AsyncMock()
    mock_adapter.scrape = AsyncMock(return_value=_scrape_result())

    with (
        patch("proplogix.pipeline.orchestrator.get_adapter", return_value=mock_adapter),
        patch(
            "proplogix.pipeline.orchestrator.extract_property",
            AsyncMock(side_effect=ValueError("Claude returned garbage")),
        ),
        patch("proplogix.pipeline.orchestrator.save_job", AsyncMock()),
    ):
        job = await run("123 Main St", "sarasota_fl")

    assert job.disposition == Disposition.FAILED
    assert len(job.steps) == 2
    assert job.steps[0].step == StepName.SCRAPE
    assert job.steps[0].success is True
    assert job.steps[1].step == StepName.EXTRACT
    assert job.steps[1].success is False
    assert job.completed_at is not None


@pytest.mark.unit
async def test_unknown_county_returns_failed_job() -> None:
    """Unknown county_code -> ValueError from get_adapter -> FAILED job."""
    with patch("proplogix.pipeline.orchestrator.save_job", AsyncMock()):
        job = await run("123 Main St", "nonexistent_county")

    assert job.disposition == Disposition.FAILED
    assert len(job.steps) == 1
    assert job.steps[0].step == StepName.SCRAPE
    assert job.steps[0].success is False
    assert "No adapter registered" in (job.steps[0].error or "")
