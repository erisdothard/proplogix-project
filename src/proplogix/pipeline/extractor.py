"""Claude-backed structured extraction with per-field confidence scoring.

Stub with typed interface. Full Claude tool-use implementation in a later prompt.
"""

from __future__ import annotations

from dataclasses import dataclass

from proplogix.pipeline.models import PropertyRecord, ScrapeResult


@dataclass(frozen=True)
class ExtractionResult:
    """Output from the Claude extraction step."""

    record: PropertyRecord
    tokens_in: int
    tokens_out: int
    cost_usd: float


async def extract_property(scrape: ScrapeResult) -> ExtractionResult:
    """Extract structured property data from raw HTML using Claude.

    Stub — real implementation in a later build prompt.
    """
    raise NotImplementedError("extract_property not yet implemented")
