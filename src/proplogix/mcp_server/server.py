"""MCP server exposing the extraction pipeline as agent-callable tools.

The same orchestrator that powers the FastAPI gateway is wrapped here as
MCP tools. Agents (Claude Code, Claude Desktop, future PropLogix internal
agents) can call these tools without writing HTTP client code.

Run with: `python -m proplogix.mcp_server.server`
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import structlog
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

from proplogix.adapters import ADAPTER_REGISTRY
from proplogix.observability.store import (
    get_job,
    init_store,
)
from proplogix.observability.store import (
    list_jobs as store_list_jobs,
)
from proplogix.observability.tracing import configure_logging
from proplogix.pipeline import orchestrator
from proplogix.pipeline.models import Disposition

logger = structlog.get_logger(__name__)


server: Server = Server("proplogix-extraction-pipeline")


@server.list_tools()  # type: ignore[no-untyped-call,untyped-decorator]
async def list_tools() -> list[Tool]:
    """Declare the tools this MCP server exposes to agents."""
    return [
        Tool(
            name="extract_property",
            description=(
                "Extract structured property data from a county property appraiser site. "
                "Runs the full pipeline: scrape with Playwright, extract with Claude tool use "
                "with per-field confidence scoring, validate, route. "
                "Returns a job record containing the extracted PropertyRecord (if successful), "
                "a routing decision (auto_approve, human_review, or reject), and full trace. "
                "Use this when you need fresh extracted data for a specific address."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "address": {
                        "type": "string",
                        "description": "Full property address (street, city, state)",
                        "minLength": 5,
                        "maxLength": 500,
                    },
                    "county_code": {
                        "type": "string",
                        "description": (
                            "County identifier. Call list_counties to see available codes. "
                            "Examples: 'sarasota_fl', 'miami_dade_fl'."
                        ),
                        "minLength": 2,
                        "maxLength": 50,
                    },
                },
                "required": ["address", "county_code"],
            },
        ),
        Tool(
            name="get_job",
            description=(
                "Look up a specific past extraction job by job_id. "
                "Returns the full job record including the extracted property data, "
                "step-by-step trace, routing decision, and cost. "
                "Use this when investigating a specific job or comparing past results."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "job_id": {
                        "type": "string",
                        "description": "The unique job identifier returned by extract_property",
                    },
                },
                "required": ["job_id"],
            },
        ),
        Tool(
            name="list_jobs",
            description=(
                "List recent extraction jobs ordered by start time descending. "
                "Optional filters: by county, by disposition (auto_approve, human_review, reject, failed). "
                "Use this for batch analysis, finding all recent failures, or comparing extractions "
                "for the same property over time."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Max number of jobs to return (1-100, default 20)",
                        "minimum": 1,
                        "maximum": 100,
                        "default": 20,
                    },
                    "offset": {
                        "type": "integer",
                        "description": "Number of jobs to skip for pagination",
                        "minimum": 0,
                        "default": 0,
                    },
                    "county_code": {
                        "type": "string",
                        "description": "Filter by county code (e.g., 'sarasota_fl')",
                    },
                    "disposition": {
                        "type": "string",
                        "description": "Filter by disposition",
                        "enum": [d.value for d in Disposition],
                    },
                },
            },
        ),
        Tool(
            name="list_counties",
            description=(
                "List all counties with available extraction adapters. "
                "Use this before calling extract_property if you don't know which county_code to use."
            ),
            inputSchema={"type": "object", "properties": {}},
        ),
    ]


@server.call_tool()  # type: ignore[untyped-decorator]
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    """Dispatch tool calls from the MCP client to the underlying pipeline."""
    log = logger.bind(tool=name, arguments=arguments)
    log.info("mcp_tool_called")

    if name == "extract_property":
        address = arguments["address"]
        county_code = arguments["county_code"]
        job = await orchestrator.run(address=address, county_code=county_code)
        return [TextContent(type="text", text=job.model_dump_json(indent=2))]

    if name == "get_job":
        job_id = arguments["job_id"]
        found = await get_job(job_id)
        if found is None:
            return [
                TextContent(
                    type="text",
                    text=f'{{"error": "Job {job_id!r} not found"}}',
                ),
            ]
        return [TextContent(type="text", text=found.model_dump_json(indent=2))]

    if name == "list_jobs":
        disposition = arguments.get("disposition")
        items, total = await store_list_jobs(
            limit=arguments.get("limit", 20),
            offset=arguments.get("offset", 0),
            county_code=arguments.get("county_code"),
            disposition=Disposition(disposition) if disposition else None,
        )
        payload = {
            "total": total,
            "items": [
                {
                    "job_id": j.job_id,
                    "address": j.address,
                    "county_code": j.county_code,
                    "started_at": j.started_at.isoformat(),
                    "disposition": j.disposition.value if j.disposition else None,
                    "weakest_confidence": (
                        j.route_decision.weakest_confidence
                        if j.route_decision is not None
                        else None
                    ),
                    "total_cost_usd": j.total_cost_usd,
                }
                for j in items
            ],
        }
        return [TextContent(type="text", text=json.dumps(payload, indent=2))]

    if name == "list_counties":
        counties = [
            {
                "code": code,
                "display_name": cls.display_name,
                "state": cls.state,
            }
            for code, cls in ADAPTER_REGISTRY.items()
        ]
        return [TextContent(type="text", text=json.dumps(counties, indent=2))]

    return [TextContent(type="text", text=f'{{"error": "Unknown tool: {name!r}"}}')]


async def main() -> None:
    """Run the MCP server over stdio (the standard transport for local agents)."""
    configure_logging()
    await init_store()
    logger.info("mcp_server_starting")
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


if __name__ == "__main__":
    asyncio.run(main())
