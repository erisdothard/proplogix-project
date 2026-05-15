#!/usr/bin/env bash
# Self-diagnosing MCP fix script for Antigravity's Claude Code Chat extension.
# Runs every diagnostic, applies fixes where possible, prints a clear final verdict.

set -u  # Don't use -e here — we want to keep running diagnostics even if one fails

cd "$(dirname "$0")/.."
PROJECT_ROOT="$(pwd)"

# Color codes for clarity
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

pass()  { echo -e "${GREEN}[PASS]${NC} $1"; }
fail()  { echo -e "${RED}[FAIL]${NC} $1"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $1"; }
info()  { echo -e "${BLUE}[INFO]${NC} $1"; }
fixed() { echo -e "${GREEN}[FIXED]${NC} $1"; }

echo ""
echo "==================================================================="
echo "  MCP Wiring Diagnostic for Antigravity Claude Code Chat"
echo "==================================================================="
echo ""

ERRORS=()
WARNINGS=()

# ---- DIAGNOSTIC 1: .env exists and has API key ----
info "Checking .env file..."
if [ ! -f .env ]; then
    if [ -f .env.example ]; then
        cp .env.example .env
        fixed ".env was missing; created from .env.example"
        warn "You still need to add your API key to .env before MCP will work"
        ERRORS+=("Add ANTHROPIC_API_KEY to .env, then re-run this script")
    else
        fail ".env not found AND .env.example missing"
        ERRORS+=("Create .env with ANTHROPIC_API_KEY=sk-ant-...")
    fi
else
    pass ".env exists"
fi

API_KEY=""
if [ -f .env ]; then
    API_KEY=$(grep '^ANTHROPIC_API_KEY=' .env 2>/dev/null | sed 's/^ANTHROPIC_API_KEY=//' | tr -d '"' | tr -d "'" | tr -d ' ')
    if [ -z "$API_KEY" ] || [[ "$API_KEY" == *"your-key"* ]] || [[ "$API_KEY" == *"REPLACE"* ]]; then
        fail "ANTHROPIC_API_KEY is empty or placeholder in .env"
        ERRORS+=("Edit .env, set ANTHROPIC_API_KEY to a real sk-ant-... value")
    else
        pass "API key present (${API_KEY:0:16}...)"
    fi
fi

# ---- DIAGNOSTIC 2: Python module importable ----
info "Checking that the MCP server module is importable..."
if python3 -c "import proplogix.mcp_server.server" 2>/dev/null; then
    pass "proplogix.mcp_server.server module imports cleanly"
else
    fail "Cannot import proplogix.mcp_server.server"
    warn "Most likely cause: project not installed in this Python environment"
    ERRORS+=("Run: pip install -e \".[dev]\"")
fi

# ---- DIAGNOSTIC 3: Antigravity installed ----
info "Checking Antigravity installation..."
ANTIGRAVITY_APP=""
for candidate in "/Applications/Antigravity.app" "$HOME/Applications/Antigravity.app"; do
    if [ -d "$candidate" ]; then
        ANTIGRAVITY_APP="$candidate"
        break
    fi
done

if [ -z "$ANTIGRAVITY_APP" ]; then
    warn "Antigravity.app not found in /Applications or ~/Applications"
    WARNINGS+=("Confirm Antigravity is installed")
else
    pass "Antigravity installed at $ANTIGRAVITY_APP"
fi

# ---- DIAGNOSTIC 4: Antigravity not currently running ----
info "Checking if Antigravity is running..."
if pgrep -i "antigravity" > /dev/null 2>&1; then
    fail "Antigravity is currently running"
    ERRORS+=("Fully quit Antigravity (Cmd+Q), then re-run this script")
else
    pass "Antigravity is not running (good — config changes will be picked up on next launch)"
fi

# ---- DIAGNOSTIC 5: Claude Code Chat extension installed ----
info "Checking that the Claude Code Chat extension is installed..."
EXT_GLOB="$HOME/.antigravity/extensions/andrepimenta.claude-code-chat-"*
EXT_FOUND=""
for ext in $EXT_GLOB; do
    if [ -d "$ext" ]; then
        EXT_FOUND="$ext"
        break
    fi
done

# Try alternate path if first didn't work
if [ -z "$EXT_FOUND" ]; then
    EXT_GLOB="$HOME/Library/Application Support/Antigravity/User/extensions/andrepimenta.claude-code-chat-"*
    for ext in $EXT_GLOB; do
        if [ -d "$ext" ]; then
            EXT_FOUND="$ext"
            break
        fi
    done
fi

if [ -z "$EXT_FOUND" ]; then
    fail "AndrePimenta.claude-code-chat extension not found"
    warn "Looked in: ~/.antigravity/extensions/ and ~/Library/Application Support/Antigravity/User/extensions/"
    ERRORS+=("Install the 'Claude Code Chat' extension by AndrePimenta from the Antigravity marketplace")
else
    pass "Extension installed: $(basename "$EXT_FOUND")"
fi

# ---- DIAGNOSTIC 6: Antigravity workspace exists for this project ----
info "Finding Antigravity workspace for this project..."
WORKSPACE_ROOT="$HOME/Library/Application Support/Antigravity/User/workspaceStorage"

WORKSPACE_ID=""
if [ -d "$WORKSPACE_ROOT" ]; then
    # URL-encode the project root the same way VSCode/Antigravity does for "file://" URIs
    for ws_json in "$WORKSPACE_ROOT"/*/workspace.json; do
        if [ -f "$ws_json" ] && grep -q "$PROJECT_ROOT" "$ws_json" 2>/dev/null; then
            WORKSPACE_ID=$(basename "$(dirname "$ws_json")")
            break
        fi
    done
fi

if [ -z "$WORKSPACE_ID" ]; then
    fail "No Antigravity workspace registered for $PROJECT_ROOT"
    ERRORS+=("Open Antigravity, File -> Open Folder, choose $PROJECT_ROOT, then re-run this script")
else
    pass "Workspace ID: $WORKSPACE_ID"
fi

# ---- DIAGNOSTIC 7: Write the MCP config (if we have everything we need) ----
if [ -n "$WORKSPACE_ID" ] && [ -n "$API_KEY" ]; then
    info "Writing MCP server config..."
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

    if python3 -c "import json; json.load(open('$MCP_FILE'))" 2>/dev/null; then
        fixed "MCP config written and validated: $MCP_FILE"
    else
        fail "Generated MCP config has invalid JSON"
        ERRORS+=("Internal script bug — please report")
    fi
fi

# ---- DIAGNOSTIC 8: Quick smoke test — can the MCP server actually start? ----
info "Smoke-testing the MCP server (3 second timeout)..."
if [ -n "$API_KEY" ]; then
    # Try to launch the server, give it 3 seconds, then kill it
    # If it crashes immediately (non-zero exit), that's a real problem
    TIMEOUT_RESULT=$(
        ANTHROPIC_API_KEY="$API_KEY" \
        DATABASE_URL="sqlite+aiosqlite:///./traces.db" \
        LOG_LEVEL="INFO" \
        timeout 3 python3 -m proplogix.mcp_server.server </dev/null 2>&1 || true
    )

    if echo "$TIMEOUT_RESULT" | grep -qi "error\|exception\|traceback\|importerror\|modulenotfounderror"; then
        fail "MCP server fails to start"
        echo "  Server output (first 20 lines):"
        echo "$TIMEOUT_RESULT" | head -20 | sed 's/^/    /'
        ERRORS+=("Fix the error above before Antigravity can launch the MCP server")
    else
        pass "MCP server launches without immediate errors"
    fi
fi

# ---- FINAL VERDICT ----
echo ""
echo "==================================================================="
if [ ${#ERRORS[@]} -eq 0 ]; then
    echo -e "${GREEN}  ALL DIAGNOSTICS PASSED${NC}"
    echo ""
    echo "  Final steps to activate MCP in Antigravity:"
    echo "    1. Make sure Antigravity is fully quit (Cmd+Q)"
    echo "    2. Reopen Antigravity"
    echo "    3. Open the project folder if it isn't already"
    echo "    4. In the Claude Code Chat panel, type:"
    echo "         Use the list_counties tool to show me available counties."
    echo ""
    echo "    If Claude returns structured JSON, MCP is live."
    echo "    If Claude says 'I don't have a list_counties tool' or shows"
    echo "    a markdown table from source files, the extension didn't"
    echo "    pick up the config — check Antigravity's Output panel"
    echo "    (View -> Output, select 'Claude Code Chat' from dropdown)"
    echo "    for actual error messages."
else
    echo -e "${RED}  ${#ERRORS[@]} PROBLEM(S) FOUND${NC}"
    echo ""
    echo "  Do these in order:"
    for i in "${!ERRORS[@]}"; do
        echo "    $((i+1)). ${ERRORS[$i]}"
    done
    echo ""
    echo "  Then re-run: ./scripts/fix_mcp.sh"
fi

if [ ${#WARNINGS[@]} -gt 0 ]; then
    echo ""
    echo "  Warnings (non-blocking):"
    for w in "${WARNINGS[@]}"; do
        echo "    - $w"
    done
fi
echo "==================================================================="
echo ""
