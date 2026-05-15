"""structlog configuration for the application.

Call configure_logging() once at process startup (FastAPI startup event,
Streamlit app init, or CLI entry point). After that, get a logger via
`structlog.get_logger(__name__)` from any module.
"""

from __future__ import annotations

import logging
import sys

import structlog

from proplogix.config import settings


def configure_logging() -> None:
    """Set up structlog to emit JSON for production, pretty for development."""
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=log_level,
    )

    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    # Pretty in dev, JSON in production. Default to JSON.
    if settings.log_level.upper() == "DEBUG":
        renderer: structlog.types.Processor = structlog.dev.ConsoleRenderer(colors=True)
    else:
        renderer = structlog.processors.JSONRenderer()

    structlog.configure(
        processors=[*shared_processors, renderer],
        wrapper_class=structlog.make_filtering_bound_logger(log_level),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
