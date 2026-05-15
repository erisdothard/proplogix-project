"""Abstract base class that every county adapter must implement.

The pipeline never imports concrete adapters directly. It looks up
the right adapter by county code through the adapter registry.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from proplogix.pipeline.models import ScrapeResult


class Adapter(ABC):
    """Contract for per-county scrapers.

    Subclass this for each county. The orchestrator selects the
    correct adapter by county_code and calls scrape(address) to
    produce a ScrapeResult that flows into the Claude extractor.
    """

    county_code: str
    display_name: str
    state: str
    base_url: str

    @abstractmethod
    async def scrape(self, address: str) -> ScrapeResult:
        """Run the full scrape flow for one address.

        Must respect rate limits, retry on transient failures,
        and honor robots.txt. Returns a ScrapeResult containing
        the raw HTML and metadata about the fetch.
        """
        ...

    @abstractmethod
    async def check_robots_txt(self) -> bool:
        """Verify scraping is allowed under the site's robots.txt."""
        ...
