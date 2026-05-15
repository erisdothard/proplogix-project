#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
PROJECT_ROOT="$(pwd)"
echo "Project root: $PROJECT_ROOT"

if [ ! -f .env ]; then
    echo "ERROR: .env not found"
    exit 1
fi

API_KEY=$(grep '^ANTHROPIC_API_KEY=' .env | sed 's/^ANTHROPIC_API_KEY=//' | tr -d '"' | tr -d "'")
if [ -z "$API_KEY" ]; then
    echo "ERROR: ANTHROPIC_API_KEY is empty in .env"
    exit 1
fi
echo "API key loaded (${API_KEY:0:16}...)"

WORKSPACE_ROOT="$HOME/Library/Application Support/Antigravity/User/workspaceStorage"
WORKSPACE_ID=""
for ws_json in "$WORKSPACE_ROOT"/*/workspace.json; do
    if grep -q "$PROJECT_ROOT" "$ws_json" 2>/dev/null; then
        WORKSPACE_ID=$(basename "$(dirname "$ws_json")")
        break
    fi
done

if [ -z "$WORKSPACE_ID" ]; then
    echo "ERROR: No Antigravity workspace found for $PROJECT_ROOT"
    exit 1
fi
echo "Workspace ID: $WORKSPACE_ID"

MCP_DIR="$WORKSPACE_ROOT/$WORKSPACE_ID/AndrePimenta.claude-code-chat/mcp"
mkdir -p "$MCP_DIR"
MCP_FILE="$MCP_DIR/mcp-servers.json"

cat > "$MCP_FILE" <<JSON_EOF
{
  "mcpServers": {
    "proplogix-extraction-pipeline": {
      "type": "stdio",
      "command": "python",
      "args": ["-m", "proplogix.mcp_server.server"],
      "cwd": "$PROJECT_ROOT",
      "env": {
        "ANTHROPIC_API_KEY": "$API_KEY",
        "DATABASE_URL": "sqlite+aiosqlite:///./traces.db",
        "LOG_LEVEL": "INFO"
      }
    }
  }
}
JSON_EOF

python3 -c "import json; json.load(open('$MCP_FILE'))" && echo "Config written: $MCP_FILE"
echo "Now: fully quit Antigravity (Cmd+Q), reopen, ask for list_counties."
