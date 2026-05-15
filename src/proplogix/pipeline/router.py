"""Routing logic: decides each job's disposition based on weakest field confidence.

This is intentionally a small pure function. No IO, no external calls, no state.
The orchestrator calls it and writes the resulting RouteDecision to the trace.
"""

from __future__ import annotations

from proplogix.pipeline.models import Disposition, PropertyRecord, RouteDecision

AUTO_APPROVE_THRESHOLD = 80.0
HUMAN_REVIEW_THRESHOLD = 50.0


def route(record: PropertyRecord) -> RouteDecision:
    """Decide a job's disposition based on the weakest field's confidence.

    Confidence >= 80: auto_approve
    50 <= Confidence < 80: human_review
    Confidence < 50: reject

    Args:
        record: The validated PropertyRecord from the Claude extractor.

    Returns:
        RouteDecision with disposition, weakest field metadata, and reasoning.
    """
    weakest_conf, weakest_field = record.weakest_confidence()

    if weakest_conf >= AUTO_APPROVE_THRESHOLD:
        disposition = Disposition.AUTO_APPROVE
        reason = (
            f"All fields above auto-approve threshold of "
            f"{AUTO_APPROVE_THRESHOLD}. Weakest was {weakest_field} at {weakest_conf}."
        )
    elif weakest_conf >= HUMAN_REVIEW_THRESHOLD:
        disposition = Disposition.HUMAN_REVIEW
        reason = (
            f"Weakest field {weakest_field} at {weakest_conf} is below "
            f"{AUTO_APPROVE_THRESHOLD} but above {HUMAN_REVIEW_THRESHOLD}. "
            f"Routing to human review."
        )
    else:
        disposition = Disposition.REJECT
        reason = (
            f"Weakest field {weakest_field} at {weakest_conf} is below "
            f"{HUMAN_REVIEW_THRESHOLD}. Rejecting."
        )

    return RouteDecision(
        disposition=disposition,
        weakest_confidence=weakest_conf,
        weakest_field=weakest_field,
        reason=reason,
    )
