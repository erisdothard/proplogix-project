"""Unit tests for the confidence-based router."""

from __future__ import annotations

import pytest

from proplogix.pipeline.models import Disposition, FieldExtraction, PropertyRecord
from proplogix.pipeline.router import route


def _field(
    value: str | float | None = "test",
    confidence: float = 90.0,
    reason: str = "Clearly visible on page",
) -> FieldExtraction:
    return FieldExtraction(value=value, confidence=confidence, reason=reason)


def _record(default_conf: float = 90.0, **overrides: float) -> PropertyRecord:
    """Build a PropertyRecord where all fields have default_conf except overrides."""
    fields = {
        "owner": _field("John Smith", default_conf),
        "property_address": _field("123 Main St", default_conf),
        "parcel_id": _field("0001-00-0001", default_conf),
        "assessed_value": _field(250000.0, default_conf),
        "legal_description": _field("LOT 1 BLK A", default_conf),
    }
    for name, conf in overrides.items():
        fields[name] = _field(fields[name].value, conf)
    return PropertyRecord(**fields)


@pytest.mark.unit
def test_high_confidence_auto_approves() -> None:
    """Confidence 95 on all fields -> AUTO_APPROVE."""
    decision = route(_record(95.0))
    assert decision.disposition == Disposition.AUTO_APPROVE


@pytest.mark.unit
def test_boundary_80_auto_approves() -> None:
    """Confidence exactly 80 -> AUTO_APPROVE (boundary)."""
    decision = route(_record(80.0))
    assert decision.disposition == Disposition.AUTO_APPROVE


@pytest.mark.unit
def test_79_routes_to_human_review() -> None:
    """Confidence 79 -> HUMAN_REVIEW."""
    decision = route(_record(79.0))
    assert decision.disposition == Disposition.HUMAN_REVIEW


@pytest.mark.unit
def test_boundary_50_routes_to_human_review() -> None:
    """Confidence exactly 50 -> HUMAN_REVIEW (boundary)."""
    decision = route(_record(50.0))
    assert decision.disposition == Disposition.HUMAN_REVIEW


@pytest.mark.unit
def test_49_rejects() -> None:
    """Confidence 49 -> REJECT."""
    decision = route(_record(49.0))
    assert decision.disposition == Disposition.REJECT


@pytest.mark.unit
def test_zero_confidence_rejects() -> None:
    """Confidence 0 -> REJECT."""
    decision = route(_record(0.0))
    assert decision.disposition == Disposition.REJECT


@pytest.mark.unit
def test_weakest_field_captured_correctly() -> None:
    """When one field is weaker than the rest, its name is in the decision."""
    record = _record(95.0, legal_description=30.0)
    decision = route(record)
    assert decision.weakest_field == "legal_description"
    assert decision.weakest_confidence == 30.0
    assert decision.disposition == Disposition.REJECT


@pytest.mark.unit
def test_mixed_fields_routes_by_weakest() -> None:
    """Multiple fields at different levels — route uses the weakest."""
    record = _record(95.0, parcel_id=65.0)
    decision = route(record)
    assert decision.weakest_field == "parcel_id"
    assert decision.weakest_confidence == 65.0
    assert decision.disposition == Disposition.HUMAN_REVIEW
