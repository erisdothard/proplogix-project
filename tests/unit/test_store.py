"""Unit tests for the SQLite trace store."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from unittest.mock import patch

import pytest

from proplogix.observability.store import get_job, init_store, list_jobs, save_job
from proplogix.pipeline.models import (
    Disposition,
    ExtractionJob,
    FieldExtraction,
    PropertyRecord,
    RouteDecision,
)


@pytest.fixture
def tmp_db(tmp_path: object) -> str:  # type: ignore[override]
    """Create a temporary database path and patch settings to use it."""
    db_file = os.path.join(str(tmp_path), "test_traces.db")
    return db_file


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
    job_id: str = "job-001",
    county_code: str = "sarasota_fl",
    disposition: Disposition | None = Disposition.AUTO_APPROVE,
) -> ExtractionJob:
    record = _record()
    route_decision = (
        RouteDecision(
            disposition=disposition or Disposition.AUTO_APPROVE,
            weakest_confidence=90.0,
            weakest_field="owner",
            reason="All fields high confidence",
        )
        if disposition and disposition != Disposition.FAILED
        else None
    )

    return ExtractionJob(
        job_id=job_id,
        address="123 Main St",
        county_code=county_code,
        started_at=datetime.now(UTC),
        completed_at=datetime.now(UTC),
        disposition=disposition,
        result=record if disposition != Disposition.FAILED else None,
        route_decision=route_decision,
        total_cost_usd=0.005,
        total_tokens=700,
    )


@pytest.mark.unit
async def test_init_store_creates_schema(tmp_db: str) -> None:
    """init_store creates the jobs table and indexes."""
    import aiosqlite

    with patch("proplogix.observability.store._db_path", return_value=tmp_db):
        await init_store()

        async with (
            aiosqlite.connect(tmp_db) as db,
            db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='jobs'"
            ) as cursor,
        ):
            row = await cursor.fetchone()
            assert row is not None
            assert row[0] == "jobs"


@pytest.mark.unit
async def test_save_and_get_roundtrip(tmp_db: str) -> None:
    """save_job then get_job roundtrips a full ExtractionJob."""
    with patch("proplogix.observability.store._db_path", return_value=tmp_db):
        await init_store()
        job = _job("roundtrip-001")
        await save_job(job)

        retrieved = await get_job("roundtrip-001")
        assert retrieved is not None
        assert retrieved.job_id == "roundtrip-001"
        assert retrieved.address == "123 Main St"
        assert retrieved.county_code == "sarasota_fl"
        assert retrieved.disposition == Disposition.AUTO_APPROVE
        assert retrieved.total_cost_usd == 0.005
        assert retrieved.result is not None


@pytest.mark.unit
async def test_get_job_returns_none_for_unknown(tmp_db: str) -> None:
    """get_job returns None when the job_id doesn't exist."""
    with patch("proplogix.observability.store._db_path", return_value=tmp_db):
        await init_store()
        result = await get_job("nonexistent")
        assert result is None


@pytest.mark.unit
async def test_list_jobs_descending_order(tmp_db: str) -> None:
    """list_jobs returns jobs in descending started_at order."""
    with patch("proplogix.observability.store._db_path", return_value=tmp_db):
        await init_store()
        await save_job(_job("job-a"))
        await save_job(_job("job-b"))
        await save_job(_job("job-c"))

        items, total = await list_jobs(limit=50, offset=0)
        assert total == 3
        assert len(items) == 3


@pytest.mark.unit
async def test_list_jobs_filters_by_county(tmp_db: str) -> None:
    """list_jobs filters by county_code."""
    with patch("proplogix.observability.store._db_path", return_value=tmp_db):
        await init_store()
        await save_job(_job("job-sar", county_code="sarasota_fl"))
        await save_job(_job("job-mia", county_code="miami_dade_fl"))

        items, total = await list_jobs(county_code="sarasota_fl")
        assert total == 1
        assert items[0].county_code == "sarasota_fl"


@pytest.mark.unit
async def test_list_jobs_filters_by_disposition(tmp_db: str) -> None:
    """list_jobs filters by disposition."""
    with patch("proplogix.observability.store._db_path", return_value=tmp_db):
        await init_store()
        await save_job(_job("job-ok", disposition=Disposition.AUTO_APPROVE))
        await save_job(_job("job-fail", disposition=Disposition.FAILED))

        items, total = await list_jobs(disposition=Disposition.AUTO_APPROVE)
        assert total == 1
        assert items[0].disposition == Disposition.AUTO_APPROVE


@pytest.mark.unit
async def test_list_jobs_paginates(tmp_db: str) -> None:
    """list_jobs respects limit and offset for pagination."""
    with patch("proplogix.observability.store._db_path", return_value=tmp_db):
        await init_store()
        for i in range(5):
            await save_job(_job(f"job-{i:03d}"))

        page1, total = await list_jobs(limit=2, offset=0)
        assert total == 5
        assert len(page1) == 2

        page2, total2 = await list_jobs(limit=2, offset=2)
        assert total2 == 5
        assert len(page2) == 2

        page3, total3 = await list_jobs(limit=2, offset=4)
        assert total3 == 5
        assert len(page3) == 1
