"""Integration tests for the MCP server tool dispatch."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest

from proplogix.mcp_server.server import call_tool, list_tools
from proplogix.pipeline.models import (
    Disposition,
    ExtractionJob,
    FieldExtraction,
    PropertyRecord,
    RouteDecision,
)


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
@pytest.mark.anyio
async def test_list_tools_returns_four_tools() -> None:
    """list_tools returns exactly 4 tools with expected names."""
    tools = await list_tools()
    assert len(tools) == 4
    names = {t.name for t in tools}
    assert names == {"extract_property", "get_job", "list_jobs", "list_counties"}


@pytest.mark.integration
@pytest.mark.anyio
async def test_call_tool_list_counties() -> None:
    """call_tool('list_counties') returns JSON with sarasota and miami_dade."""
    result = await call_tool("list_counties", {})
    assert len(result) == 1
    data = json.loads(result[0].text)
    codes = {c["code"] for c in data}
    assert "sarasota_fl" in codes
    assert "miami_dade_fl" in codes


@pytest.mark.integration
@pytest.mark.anyio
async def test_call_tool_get_job_not_found() -> None:
    """call_tool('get_job') returns error message for unknown job."""
    with patch(
        "proplogix.mcp_server.server.get_job",
        AsyncMock(return_value=None),
    ):
        result = await call_tool("get_job", {"job_id": "nonexistent"})
    assert len(result) == 1
    data = json.loads(result[0].text)
    assert "error" in data


@pytest.mark.integration
@pytest.mark.anyio
async def test_call_tool_list_jobs() -> None:
    """call_tool('list_jobs') returns the expected JSON structure."""
    jobs = [_job(f"job-{i:03d}") for i in range(3)]
    with patch(
        "proplogix.mcp_server.server.store_list_jobs",
        AsyncMock(return_value=(jobs, 3)),
    ):
        result = await call_tool("list_jobs", {"limit": 5})
    assert len(result) == 1
    data = json.loads(result[0].text)
    assert data["total"] == 3
    assert len(data["items"]) == 3
    assert data["items"][0]["job_id"] == "job-000"


@pytest.mark.integration
@pytest.mark.anyio
async def test_call_tool_extract_property() -> None:
    """call_tool('extract_property') calls orchestrator with correct args."""
    mock_job = _job()
    with patch(
        "proplogix.mcp_server.server.orchestrator.run",
        AsyncMock(return_value=mock_job),
    ) as mock_run:
        result = await call_tool(
            "extract_property",
            {"address": "123 Main St, Sarasota, FL", "county_code": "sarasota_fl"},
        )
    mock_run.assert_called_once_with(
        address="123 Main St, Sarasota, FL",
        county_code="sarasota_fl",
    )
    assert len(result) == 1
    data = json.loads(result[0].text)
    assert data["job_id"] == "test-job-001"
    assert data["disposition"] == "auto_approve"
