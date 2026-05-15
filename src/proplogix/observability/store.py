"""SQLite-backed trace store for extraction jobs.

Every completed (or failed) job is persisted with its full step trace,
result, route decision, and aggregate cost/token totals. The FastAPI
gateway and the Streamlit dashboard both read from here.

For the demo, SQLite is sufficient. For production, swap for Postgres
by replacing the connection string and the SQL is largely compatible.
"""

from __future__ import annotations

from pathlib import Path

import aiosqlite
import structlog

from proplogix.config import settings
from proplogix.pipeline.models import Disposition, ExtractionJob

logger = structlog.get_logger(__name__)


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    address TEXT NOT NULL,
    county_code TEXT NOT NULL,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    disposition TEXT,
    weakest_confidence REAL,
    weakest_field TEXT,
    total_cost_usd REAL NOT NULL DEFAULT 0,
    total_tokens INTEGER NOT NULL DEFAULT 0,
    job_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_jobs_started_at ON jobs(started_at);
CREATE INDEX IF NOT EXISTS idx_jobs_county ON jobs(county_code);
CREATE INDEX IF NOT EXISTS idx_jobs_disposition ON jobs(disposition);
"""


def _db_path() -> str:
    """Return the local SQLite file path from DATABASE_URL."""
    url = settings.database_url
    # Strip "sqlite+aiosqlite:///" prefix
    if "://" in url:
        return url.split("://", 1)[1].lstrip("/")
    return url


async def init_store() -> None:
    """Create the database file and schema if they don't exist."""
    path = _db_path()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(path) as db:
        await db.executescript(SCHEMA_SQL)
        await db.commit()
    logger.info("trace_store_initialized", path=path)


async def save_job(job: ExtractionJob) -> None:
    """Persist a complete job (success or failure) to the trace store."""
    path = _db_path()
    weakest_confidence: float | None = None
    weakest_field: str | None = None
    if job.route_decision is not None:
        weakest_confidence = job.route_decision.weakest_confidence
        weakest_field = job.route_decision.weakest_field

    job_json = job.model_dump_json()

    async with aiosqlite.connect(path) as db:
        await db.execute(
            """
            INSERT OR REPLACE INTO jobs (
                job_id, address, county_code, started_at, completed_at,
                disposition, weakest_confidence, weakest_field,
                total_cost_usd, total_tokens, job_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job.job_id,
                job.address,
                job.county_code,
                job.started_at.isoformat(),
                job.completed_at.isoformat() if job.completed_at else None,
                job.disposition.value if job.disposition else None,
                weakest_confidence,
                weakest_field,
                job.total_cost_usd,
                job.total_tokens,
                job_json,
            ),
        )
        await db.commit()


async def get_job(job_id: str) -> ExtractionJob | None:
    """Fetch one job by ID."""
    path = _db_path()
    async with (
        aiosqlite.connect(path) as db,
        db.execute(
            "SELECT job_json FROM jobs WHERE job_id = ?",
            (job_id,),
        ) as cursor,
    ):
        row = await cursor.fetchone()

    if row is None:
        return None
    return ExtractionJob.model_validate_json(row[0])


async def list_jobs(
    limit: int = 50,
    offset: int = 0,
    county_code: str | None = None,
    disposition: Disposition | None = None,
) -> tuple[list[ExtractionJob], int]:
    """List jobs ordered by started_at desc, with optional filters.

    Returns (items, total_count).
    """
    path = _db_path()
    where: list[str] = []
    params: list[object] = []
    if county_code is not None:
        where.append("county_code = ?")
        params.append(county_code)
    if disposition is not None:
        where.append("disposition = ?")
        params.append(disposition.value)

    where_sql = f"WHERE {' AND '.join(where)}" if where else ""

    async with aiosqlite.connect(path) as db:
        async with db.execute(
            f"SELECT COUNT(*) FROM jobs {where_sql}",
            params,
        ) as cursor:
            row = await cursor.fetchone()
            total = int(row[0]) if row else 0

        async with db.execute(
            f"""
            SELECT job_json FROM jobs {where_sql}
            ORDER BY started_at DESC
            LIMIT ? OFFSET ?
            """,
            [*params, limit, offset],
        ) as cursor:
            rows = await cursor.fetchall()

    items = [ExtractionJob.model_validate_json(r[0]) for r in rows]
    return items, total


async def metrics(window_hours: int = 24) -> dict[str, object]:
    """Aggregate stats over the last N hours."""
    path = _db_path()
    async with aiosqlite.connect(path) as db:
        async with db.execute(
            """
            SELECT COUNT(*) AS total,
                   COALESCE(SUM(total_cost_usd), 0) AS total_cost,
                   AVG(weakest_confidence) AS avg_conf
            FROM jobs
            WHERE started_at >= datetime('now', ?)
            """,
            (f"-{window_hours} hours",),
        ) as cursor:
            row = await cursor.fetchone()
            total = int(row[0]) if row else 0
            total_cost = float(row[1]) if row and row[1] is not None else 0.0
            avg_conf = float(row[2]) if row and row[2] is not None else 0.0

        async with db.execute(
            """
            SELECT disposition, COUNT(*) FROM jobs
            WHERE started_at >= datetime('now', ?)
            GROUP BY disposition
            """,
            (f"-{window_hours} hours",),
        ) as cursor:
            by_disposition_rows = await cursor.fetchall()
            by_disposition = {(r[0] or "unknown"): int(r[1]) for r in by_disposition_rows}

        async with db.execute(
            """
            SELECT county_code, COUNT(*) FROM jobs
            WHERE started_at >= datetime('now', ?)
            GROUP BY county_code
            """,
            (f"-{window_hours} hours",),
        ) as cursor:
            by_county_rows = await cursor.fetchall()
            by_county = {r[0]: int(r[1]) for r in by_county_rows}

    success_rate = 0.0
    if total > 0:
        successful = by_disposition.get(Disposition.AUTO_APPROVE.value, 0) + by_disposition.get(
            Disposition.HUMAN_REVIEW.value,
            0,
        )
        success_rate = successful / total

    return {
        "window_hours": window_hours,
        "total_jobs": total,
        "success_rate": success_rate,
        "avg_confidence": avg_conf,
        "total_cost_usd": total_cost,
        "by_disposition": by_disposition,
        "by_county": by_county,
    }
