"""FastAPI dependencies for shared concerns: auth, settings, etc."""

from __future__ import annotations

import os

from fastapi import Header, HTTPException, status

# For the demo we use a single env-configured API key. Production would
# look up keys in a database, support rotation, scope, expiry, etc.
VALID_API_KEYS_ENV = "PROPLOGIX_API_KEYS"


def _valid_keys() -> set[str]:
    """Load the set of valid API keys from environment."""
    raw = os.getenv(VALID_API_KEYS_ENV, "")
    return {k.strip() for k in raw.split(",") if k.strip()}


async def require_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> str:
    """Validate the X-API-Key header and return the key on success.

    For the demo, if no keys are configured we allow all requests with a
    warning log. In production you'd fail closed.
    """
    valid = _valid_keys()
    if not valid:
        # Demo mode: no keys configured, allow all
        return "demo-no-auth"
    if x_api_key is None or x_api_key not in valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )
    return x_api_key
