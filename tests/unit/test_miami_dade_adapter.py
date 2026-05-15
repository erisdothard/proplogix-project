"""Unit tests for the Miami-Dade adapter (no network)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import httpx
import pytest

from proplogix.adapters.miami_dade import MiamiDadeAdapter
from proplogix.adapters.sarasota import RobotsTxtDisallowedError


@pytest.mark.unit
async def test_robots_txt_allows_when_200_and_no_disallow() -> None:
    """200 with permissive robots.txt returns True."""
    adapter = MiamiDadeAdapter()
    mock_response = httpx.Response(200, text="User-agent: *\nAllow: /\n")

    with patch("proplogix.adapters.miami_dade.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        assert await adapter.check_robots_txt() is True


@pytest.mark.unit
async def test_robots_txt_disallows_on_pa_path() -> None:
    """200 with 'Disallow: /Apps/PA' returns False."""
    adapter = MiamiDadeAdapter()
    mock_response = httpx.Response(200, text="User-agent: *\nDisallow: /Apps/PA\n")

    with patch("proplogix.adapters.miami_dade.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        assert await adapter.check_robots_txt() is False


@pytest.mark.unit
async def test_robots_txt_allows_on_404() -> None:
    """404 means no robots.txt exists — allowed by convention."""
    adapter = MiamiDadeAdapter()
    mock_response = httpx.Response(404, text="Not Found")

    with patch("proplogix.adapters.miami_dade.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        assert await adapter.check_robots_txt() is True


@pytest.mark.unit
async def test_robots_txt_returns_false_on_network_error() -> None:
    """Network errors default to disallowed (conservative)."""
    adapter = MiamiDadeAdapter()

    with patch("proplogix.adapters.miami_dade.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.get = AsyncMock(side_effect=httpx.ConnectError("connection refused"))
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client_cls.return_value = mock_client

        assert await adapter.check_robots_txt() is False


@pytest.mark.unit
async def test_scrape_raises_when_robots_disallows() -> None:
    """scrape() should raise RobotsTxtDisallowedError when robots.txt says no."""
    adapter = MiamiDadeAdapter()

    with (
        patch.object(adapter, "check_robots_txt", AsyncMock(return_value=False)),
        pytest.raises(RobotsTxtDisallowedError),
    ):
        await adapter.scrape("123 Main St")


@pytest.mark.unit
async def test_adapter_has_correct_metadata() -> None:
    """Verify adapter class attributes are set correctly."""
    adapter = MiamiDadeAdapter()
    assert adapter.county_code == "miami_dade_fl"
    assert adapter.display_name == "Miami-Dade County"
    assert adapter.state == "FL"
    assert adapter.base_url == "https://www.miamidade.gov/Apps/PA"
