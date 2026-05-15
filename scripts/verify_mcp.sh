#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
PROJECT_ROOT="$(pwd)"
WORKSPACE_ROOT="$HOME/Library/Application Support/Antigravity/User/workspaceStorage"

WORKSPACE_ID=""
for ws_json in "$WORKSPACE_ROOT"/*/workspace.json; do
    if grep -q "$PROJECT_ROOT" "$ws_json" 2>/dev/null; then
        WORKSPACE_ID=$(basename "$(dirname "$ws_json")")
        break
    fi
done

[ -z "$WORKSPACE_ID" ] && { echo "FAIL: workspace not found"; exit 1; }
echo "PASS: workspace ($WORKSPACE_ID)"

MCP_FILE="$WORKSPACE_ROOT/$WORKSPACE_ID/AndrePimenta.claude-code-chat/mcp/mcp-servers.json"
[ ! -f "$MCP_FILE" ] && { echo "FAIL: config missing"; exit 1; }
echo "PASS: config exists"

python3 -c "import json; json.load(open('$MCP_FILE'))" 2>/dev/null || { echo "FAIL: invalid JSON"; exit 1; }
echo "PASS: JSON valid"

CONFIG_CWD=$(python3 -c "import json; print(json.load(open('$MCP_FILE'))['mcpServers']['proplogix-extraction-pipeline']['cwd'])")
[ ! -d "$CONFIG_CWD" ] && { echo "FAIL: cwd missing: $CONFIG_CWD"; exit 1; }
echo "PASS: cwd ($CONFIG_CWD)"

KEY=$(python3 -c "import json; print(json.load(open('$MCP_FILE'))['mcpServers']['proplogix-extraction-pipeline']['env']['ANTHROPIC_API_KEY'])")
[[ "$KEY" == *"REPLACE"* ]] || [ -z "$KEY" ] && { echo "FAIL: bad API key"; exit 1; }
echo "PASS: API key (${KEY:0:16}...)"

(cd "$CONFIG_CWD" && python3 -c "import proplogix.mcp_server.server" 2>/dev/null) || { echo "FAIL: module not importable"; exit 1; }
echo "PASS: module importable"

echo "All checks passed."
