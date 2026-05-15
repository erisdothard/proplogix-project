"""Sarasota County, FL property appraiser adapter.

Scrapes https://www.sc-pa.com using Playwright. The site renders search
results with JavaScript, so a real headless browser is required.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime

import httpx
import structlog
from aiolimiter import AsyncLimiter
from playwright.async_api import (
    Browser,
    BrowserContext,
    Page,
    async_playwright,
)
from playwright.async_api import (
    TimeoutError as PlaywrightTimeoutError,
)
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from proplogix.adapters.base import Adapter
from proplogix.config import settings
from proplogix.pipeline.models import ScrapeResult

logger = structlog.get_logger(__name__)


USER_AGENT = "PropLogix-Extraction-Demo/0.1 (https://github.com/erisdothard)"


class RobotsTxtDisallowedError(Exception):
    """Raised when a site's robots.txt disallows the requested scrape."""


class ScrapeFailedError(Exception):
    """Raised when a scrape fails after exhausting retries."""


class SarasotaAdapter(Adapter):
    """Adapter for the Sarasota County Property Appraiser site."""

    county_code = "sarasota_fl"
    display_name = "Sarasota County"
    state = "FL"
    base_url = "https://www.sc-pa.com"

    def __init__(self) -> None:
        """Initialize rate limiter from settings."""
        # One request per N seconds, where N comes from settings
        rate_per_second = 1.0 / settings.scrape_rate_limit_seconds
        self._limiter = AsyncLimiter(max_rate=rate_per_second, time_period=1.0)

    async def check_robots_txt(self) -> bool:
        """Fetch robots.txt and verify the search path is allowed for our User-Agent."""
        robots_url = f"{self.base_url}/robots.txt"
        log = logger.bind(county=self.county_code, robots_url=robots_url)
        log.info("checking_robots_txt")

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    robots_url,
                    headers={"User-Agent": USER_AGENT},
                )
        except httpx.HTTPError as exc:
            log.warning("robots_txt_fetch_failed", error=str(exc))
            # Conservative default: if we can't reach robots.txt, assume disallowed
            return False

        if response.status_code == 404:
            # No robots.txt means no rules — allowed by convention
            log.info("robots_txt_not_found_assuming_allowed")
            return True

        if response.status_code != 200:
            log.warning("robots_txt_unexpected_status", status=response.status_code)
            return False

        # Minimal robots.txt parsing — check each line for blanket Disallow: /
        # For production, use the `robotspy` library for proper parsing.
        has_disallow_all = False
        has_explicit_allow = False
        for line in response.text.lower().splitlines():
            stripped = line.strip()
            if stripped.startswith("disallow:") and stripped.split(":", 1)[1].strip() == "/":
                has_disallow_all = True
            if stripped.startswith("allow:") and stripped.split(":", 1)[1].strip() == "/":
                has_explicit_allow = True

        if has_disallow_all and not has_explicit_allow:
            log.warning("robots_txt_disallows_all")
            return False

        log.info("robots_txt_allows")
        return True

    async def scrape(self, address: str) -> ScrapeResult:
        """Run the full scrape flow for one address with rate limiting and retries."""
        log = logger.bind(county=self.county_code, address=address)

        # Verify robots.txt first
        allowed = await self.check_robots_txt()
        if not allowed:
            log.error("scrape_blocked_by_robots_txt")
            raise RobotsTxtDisallowedError(
                f"robots.txt disallows scraping {self.base_url} for {USER_AGENT}",
            )

        # Rate limit
        async with self._limiter:
            log.info("scrape_start")
            start = time.monotonic()

            async for attempt in AsyncRetrying(
                stop=stop_after_attempt(settings.max_retries),
                wait=wait_exponential(multiplier=2, min=2, max=30),
                retry=retry_if_exception_type(
                    (PlaywrightTimeoutError, ScrapeFailedError),
                ),
                reraise=True,
            ):
                with attempt:
                    result = await self._scrape_once(address)
                    duration_ms = int((time.monotonic() - start) * 1000)
                    log.info(
                        "scrape_complete",
                        duration_ms=duration_ms,
                        bytes_size=result.bytes_size,
                        attempt=attempt.retry_state.attempt_number,
                    )
                    return result

            # AsyncRetrying with reraise=True will raise on exhaustion;
            # the line below is unreachable but keeps the type checker happy.
            raise ScrapeFailedError("scrape failed after all retries")

    async def _scrape_once(self, address: str) -> ScrapeResult:
        """Single scrape attempt — opens browser, searches, returns rendered HTML.

        NOTE on selectors: These target the Sarasota County Property Appraiser
        site as of 2025. The exact selectors may need adjustment if the site
        redesigns. The search page uses a JavaScript-rendered form at /search.
        On first real end-to-end run, inspect the page and tweak selectors
        if the address input or submit button has changed.
        """
        async with async_playwright() as pw:
            browser: Browser = await pw.chromium.launch(headless=True)
            try:
                context: BrowserContext = await browser.new_context(
                    user_agent=USER_AGENT,
                )
                page: Page = await context.new_page()

                # Sarasota County's property search endpoint
                search_url = f"{self.base_url}/search"
                fetched_at = datetime.now(UTC)
                await page.goto(search_url, wait_until="domcontentloaded", timeout=30_000)

                # Fill the address search field
                # Selector priority: name attr > id > generic type
                address_selector = "input[name='address'], input#address, input[type='search']"
                await page.wait_for_selector(address_selector, timeout=10_000)
                await page.fill(address_selector, address)

                # Submit the form
                submit_selector = "button[type='submit'], input[type='submit']"
                await page.click(submit_selector)

                # Wait for results to render
                await page.wait_for_load_state("networkidle", timeout=20_000)

                # Capture the rendered HTML
                raw_html = await page.content()
                final_url = page.url

                return ScrapeResult(
                    county_code=self.county_code,
                    source_url=final_url,
                    raw_html=raw_html,
                    bytes_size=len(raw_html.encode("utf-8")),
                    duration_ms=0,  # set by caller via monotonic clock
                    fetched_at=fetched_at,
                )

            finally:
                await browser.close()
