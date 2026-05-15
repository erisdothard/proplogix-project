"""Eval harness: runs the pipeline against golden cases and scores results.

Run with: `pytest tests/evals/ -v -m eval`

Scoring per field:
- Exact match (for IDs, numbers): right or wrong (1 or 0)
- LLM-as-judge (for fuzzy fields like legal_description): Claude scores semantic similarity 0-1
- Numeric range: pass if extracted value falls in expected min/max range

Outputs:
- Per-case score
- Overall accuracy
- Calibration: bucketize confidence scores, check if accuracy matches stated confidence
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import structlog
from anthropic import AsyncAnthropic

from proplogix.config import settings
from proplogix.pipeline import orchestrator
from proplogix.pipeline.models import ExtractionJob, PropertyRecord

logger = structlog.get_logger(__name__)

CASES_DIR = Path(__file__).parent / "cases"


@dataclass
class FieldScore:
    """Score for one field in one case."""

    field_name: str
    passed: bool
    confidence: float
    detail: str


@dataclass
class CaseResult:
    """Result of running one eval case."""

    case_id: str
    job: ExtractionJob
    field_scores: list[FieldScore] = field(default_factory=list)

    @property
    def overall_passed(self) -> bool:
        return all(s.passed for s in self.field_scores)

    @property
    def pass_rate(self) -> float:
        if not self.field_scores:
            return 0.0
        passed = sum(1 for s in self.field_scores if s.passed)
        return passed / len(self.field_scores)


def load_cases() -> list[dict[str, Any]]:
    """Load all JSON eval cases from the cases directory."""
    cases: list[dict[str, Any]] = []
    for path in sorted(CASES_DIR.glob("*.json")):
        with path.open() as f:
            cases.append(json.load(f))
    return cases


async def score_owner(
    actual: PropertyRecord,
    expected: dict[str, Any],
) -> FieldScore:
    """Owner: case-insensitive substring match."""
    expected_owner = expected.get("owner", "")
    actual_value = actual.owner.value
    passed = isinstance(actual_value, str) and expected_owner.lower() in actual_value.lower()
    return FieldScore(
        field_name="owner",
        passed=passed,
        confidence=actual.owner.confidence,
        detail=f"expected substring={expected_owner!r}, got={actual_value!r}",
    )


async def score_parcel_id(
    actual: PropertyRecord,
    expected: dict[str, Any],
) -> FieldScore:
    """Parcel ID: exact match OR regex pattern."""
    actual_value = actual.parcel_id.value
    if not isinstance(actual_value, str):
        return FieldScore(
            field_name="parcel_id",
            passed=False,
            confidence=actual.parcel_id.confidence,
            detail=f"value is not a string: {actual_value!r}",
        )

    if "parcel_id" in expected:
        passed = actual_value == expected["parcel_id"]
        detail = f"expected exact={expected['parcel_id']!r}, got={actual_value!r}"
    elif "parcel_id_pattern" in expected:
        passed = bool(re.match(expected["parcel_id_pattern"], str(actual_value)))
        detail = f"expected pattern={expected['parcel_id_pattern']!r}, got={actual_value!r}"
    else:
        passed = True
        detail = "no expected parcel_id provided, skipping"

    return FieldScore(
        field_name="parcel_id",
        passed=passed,
        confidence=actual.parcel_id.confidence,
        detail=detail,
    )


async def score_assessed_value(
    actual: PropertyRecord,
    expected: dict[str, Any],
) -> FieldScore:
    """Assessed value: must fall within expected min/max range."""
    actual_value = actual.assessed_value.value
    if not isinstance(actual_value, int | float):
        return FieldScore(
            field_name="assessed_value",
            passed=False,
            confidence=actual.assessed_value.confidence,
            detail=f"value not numeric: {actual_value!r}",
        )

    min_val = expected.get("assessed_value_min", 0)
    max_val = expected.get("assessed_value_max", float("inf"))
    passed = min_val <= actual_value <= max_val
    return FieldScore(
        field_name="assessed_value",
        passed=passed,
        confidence=actual.assessed_value.confidence,
        detail=f"expected [{min_val}, {max_val}], got={actual_value}",
    )


async def score_legal_description_llm_judge(
    actual: PropertyRecord,
    expected: dict[str, Any],
) -> FieldScore:
    """Legal description: LLM-as-judge scores semantic similarity."""
    actual_value = actual.legal_description.value
    keywords = expected.get("legal_description_keywords", [])

    if not isinstance(actual_value, str):
        return FieldScore(
            field_name="legal_description",
            passed=False,
            confidence=actual.legal_description.confidence,
            detail=f"value not a string: {actual_value!r}",
        )

    # Quick heuristic first — all keywords present?
    keywords_present = all(kw.lower() in actual_value.lower() for kw in keywords)

    # LLM-as-judge for fuzzy similarity
    client = AsyncAnthropic(api_key=settings.anthropic_api_key)
    judge_prompt = (
        "You are evaluating whether an extracted legal property description is reasonable.\n\n"
        f"Expected (keywords that should appear): {keywords}\n"
        f"Actual extracted text: {actual_value!r}\n\n"
        "On a 0-100 scale, how confident are you the extracted text is a real legal property "
        "description that plausibly matches these keywords? Respond with ONLY the number, "
        "nothing else."
    )

    response = await client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=10,
        temperature=0,
        messages=[{"role": "user", "content": judge_prompt}],
    )

    score_text = ""
    for block in response.content:
        if hasattr(block, "text"):
            score_text += block.text

    try:
        judge_score = int(score_text.strip())
    except ValueError:
        judge_score = 0

    passed = judge_score >= 70 and keywords_present
    return FieldScore(
        field_name="legal_description",
        passed=passed,
        confidence=actual.legal_description.confidence,
        detail=f"judge_score={judge_score}, keywords_present={keywords_present}",
    )


async def run_case(case: dict[str, Any]) -> CaseResult:
    """Run the pipeline against one case and score every field."""
    case_id = case["case_id"]
    log = logger.bind(case_id=case_id)
    log.info("eval_case_start")

    job = await orchestrator.run(
        address=case["input"]["address"],
        county_code=case["input"]["county_code"],
    )

    result = CaseResult(case_id=case_id, job=job)

    if job.result is None:
        log.warning("eval_case_no_result", disposition=job.disposition)
        return result

    expected = case["expected"]
    record = job.result

    result.field_scores.append(await score_owner(record, expected))
    result.field_scores.append(await score_parcel_id(record, expected))
    result.field_scores.append(await score_assessed_value(record, expected))
    result.field_scores.append(await score_legal_description_llm_judge(record, expected))

    log.info(
        "eval_case_complete",
        pass_rate=result.pass_rate,
        overall_passed=result.overall_passed,
    )

    return result


def calibration_report(results: list[CaseResult]) -> dict[str, dict[str, float]]:
    """Bucketize field scores by stated confidence and compute actual accuracy.

    Buckets: 0-25, 25-50, 50-75, 75-100. For each bucket, accuracy = fraction passed.
    """
    buckets: dict[str, list[FieldScore]] = {
        "0-25": [],
        "25-50": [],
        "50-75": [],
        "75-100": [],
    }
    for res in results:
        for fs in res.field_scores:
            if fs.confidence < 25:
                buckets["0-25"].append(fs)
            elif fs.confidence < 50:
                buckets["25-50"].append(fs)
            elif fs.confidence < 75:
                buckets["50-75"].append(fs)
            else:
                buckets["75-100"].append(fs)

    report: dict[str, dict[str, float]] = {}
    for label, scores in buckets.items():
        if not scores:
            report[label] = {"count": 0, "accuracy": 0.0, "avg_stated_confidence": 0.0}
        else:
            accuracy = sum(1 for s in scores if s.passed) / len(scores)
            avg_conf = sum(s.confidence for s in scores) / len(scores)
            report[label] = {
                "count": float(len(scores)),
                "accuracy": accuracy,
                "avg_stated_confidence": avg_conf,
            }
    return report
