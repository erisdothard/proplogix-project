#!/usr/bin/env bash
# Start the API and Streamlit dashboard for demo purposes.
# The MCP server is launched separately by Claude Code via claude_mcp_config.json.

set -euo pipefail

cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
    echo "ERROR: .env not found. Copy .env.example to .env and add your ANTHROPIC_API_KEY."
    exit 1
fi

if ! grep -q "^ANTHROPIC_API_KEY=." .env; then
    echo "ERROR: ANTHROPIC_API_KEY is empty in .env."
    exit 1
fi

echo "Starting FastAPI gateway on http://localhost:8000 ..."
uvicorn proplogix.api.main:app --host 0.0.0.0 --port 8000 --reload &
API_PID=$!

echo "Starting Streamlit dashboard on http://localhost:8501 ..."
streamlit run src/proplogix/dashboard/app.py --server.headless true &
DASHBOARD_PID=$!

cleanup() {
    echo "Shutting down..."
    kill $API_PID $DASHBOARD_PID 2>/dev/null || true
}
trap cleanup EXIT

echo ""
echo "==================================================================="
echo "  PropLogix Extraction Pipeline is running."
echo "  - API:        http://localhost:8000/docs"
echo "  - Dashboard:  http://localhost:8501"
echo "  - MCP server: launched by Claude Code via claude_mcp_config.json"
echo "==================================================================="
echo ""
echo "Press Ctrl+C to stop."

wait
