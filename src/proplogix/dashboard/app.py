"""Streamlit dashboard reading from the trace store.

Run with: `streamlit run src/proplogix/dashboard/app.py`
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import pandas as pd
import streamlit as st

from proplogix.observability.store import (
    init_store,
)
from proplogix.observability.store import (
    list_jobs as store_list_jobs,
)
from proplogix.observability.store import (
    metrics as store_metrics,
)


def _run_async(coro: object) -> object:
    """Run an async coroutine from Streamlit's sync context."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor() as pool:
                return pool.submit(asyncio.run, coro).result()  # type: ignore[arg-type]
        return loop.run_until_complete(coro)  # type: ignore[arg-type]
    except RuntimeError:
        return asyncio.run(coro)  # type: ignore[arg-type]


# Streamlit page config
st.set_page_config(
    page_title="PropLogix Extraction Dashboard",
    page_icon="🏠",
    layout="wide",
)

# Ensure the database exists
_run_async(init_store())


def _fetch_metrics_24h() -> dict[str, object]:
    """Fetch aggregated metrics for the last 24 hours."""
    result: dict[str, object] = _run_async(store_metrics(window_hours=24))  # type: ignore[assignment]
    return result


def _fetch_recent_jobs() -> list[dict[str, object]]:
    """Fetch last 50 jobs and flatten for display."""
    from proplogix.pipeline.models import ExtractionJob

    result = _run_async(store_list_jobs(limit=50, offset=0))
    pair: tuple[list[ExtractionJob], int] = result  # type: ignore[assignment]
    items = pair[0]
    rows: list[dict[str, object]] = []
    for j in items:
        weakest_conf: float | None = (
            j.route_decision.weakest_confidence if j.route_decision else None
        )
        weakest_field: str | None = j.route_decision.weakest_field if j.route_decision else None
        rows.append(
            {
                "job_id": j.job_id,
                "address": j.address,
                "county": j.county_code,
                "started_at": j.started_at,
                "disposition": j.disposition.value if j.disposition else "—",
                "weakest_confidence": weakest_conf,
                "weakest_field": weakest_field,
                "cost_usd": round(j.total_cost_usd, 4),
            }
        )
    return rows


# --- Header ---
st.title("🏠 PropLogix Extraction Dashboard")
st.caption("Real-time observability for the property data extraction pipeline.")

col_refresh, col_window = st.columns([1, 5])
with col_refresh:
    if st.button("🔄 Refresh"):
        st.rerun()
with col_window:
    st.caption(f"Last updated: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M:%S')} UTC")


# --- Key metrics (last 24h) ---
st.subheader("Last 24 hours")
metrics = _fetch_metrics_24h()

if int(metrics["total_jobs"]) == 0:  # type: ignore[call-overload]
    st.info("No jobs yet. Run an extraction via the API to see data here.")
else:
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total jobs", str(metrics["total_jobs"]))
    m2.metric("Success rate", f"{float(metrics['success_rate']) * 100:.1f}%")  # type: ignore[arg-type]
    m3.metric("Avg confidence", f"{float(metrics['avg_confidence']):.1f}")  # type: ignore[arg-type]
    m4.metric("Total cost", f"${float(metrics['total_cost_usd']):.2f}")  # type: ignore[arg-type]


# --- Job feed ---
st.subheader("Recent jobs")
jobs = _fetch_recent_jobs()
if not jobs:
    st.info("No jobs yet.")
else:
    df = pd.DataFrame(jobs)
    st.dataframe(df, use_container_width=True, hide_index=True)


# --- Confidence over time ---
st.subheader("Weakest-field confidence over time")
if jobs:
    df_time = pd.DataFrame(jobs)
    df_time = df_time.dropna(subset=["weakest_confidence"])
    if not df_time.empty:
        df_time["date"] = pd.to_datetime(df_time["started_at"]).dt.date
        daily = df_time.groupby("date")["weakest_confidence"].mean().reset_index()
        daily.columns = ["date", "avg_weakest_confidence"]
        st.line_chart(daily.set_index("date"))
    else:
        st.caption("No confidence data yet — all jobs either failed or pending.")
else:
    st.caption("No data yet.")


# --- Per-county breakdown ---
st.subheader("By county")
by_county: dict[str, int] = metrics.get("by_county", {})  # type: ignore[assignment]
if by_county:
    county_df = pd.DataFrame(
        list(by_county.items()),
        columns=["County", "Jobs (24h)"],
    )
    st.bar_chart(county_df.set_index("County"))
else:
    st.caption("No county data yet.")


# --- By disposition ---
st.subheader("By disposition")
by_disp: dict[str, int] = metrics.get("by_disposition", {})  # type: ignore[assignment]
if by_disp:
    disp_df = pd.DataFrame(
        list(by_disp.items()),
        columns=["Disposition", "Count"],
    )
    st.bar_chart(disp_df.set_index("Disposition"))
else:
    st.caption("No disposition data yet.")


# --- Footer ---
st.divider()
st.caption(
    "Dashboard reads from the same SQLite trace store the FastAPI and MCP server write to. "
    "For production, this would point at Postgres."
)
