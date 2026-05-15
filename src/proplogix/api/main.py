"""FastAPI application entry point."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from proplogix.api.routes import router
from proplogix.observability.store import init_store
from proplogix.observability.tracing import configure_logging

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialize logging and trace store on startup."""
    configure_logging()
    await init_store()
    logger.info("application_startup_complete")
    yield
    logger.info("application_shutdown")


app = FastAPI(
    title="PropLogix Extraction Pipeline",
    description=(
        "Property data extraction API. Scrapes county property appraiser sites, "
        "extracts structured data with Claude, scores confidence per field, "
        "routes uncertain results for human review."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(router)
