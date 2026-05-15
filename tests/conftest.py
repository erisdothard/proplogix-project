"""Shared pytest fixtures."""

import pytest


@pytest.fixture
def sample_address() -> str:
    """A reusable test address."""
    return "123 Main St"
