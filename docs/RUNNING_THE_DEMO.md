# Running the demo

This is the agentic workflow demo: Claude Code calls the MCP server, which calls the orchestrator, which runs the full pipeline. The dashboard updates live as jobs complete.

## One-time setup

1. Make sure `.env` exists with your `ANTHROPIC_API_KEY` set:
```bash
   cp .env.example .env
   # Edit .env to add your key
```

2. Get the absolute path of this repo:
```bash
   pwd
```

3. Edit `claude_mcp_config.json` at the repo root:
   - Replace `REPLACE_WITH_ABSOLUTE_PATH_TO_THIS_REPO` with the output of `pwd`
   - Replace `REPLACE_WITH_YOUR_KEY` with your Anthropic API key

4. Add the config to Claude Code:
   - **macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`
   - **Linux:** `~/.config/Claude/claude_desktop_config.json`
   - **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`

   If a config file already exists at that path, merge the `mcpServers` entry from `claude_mcp_config.json` into it. Don't overwrite the whole file.

5. Restart Claude Code so it picks up the new MCP server.

## Starting the system

In one terminal, start the API and dashboard:

```bash
./scripts/start_demo.sh
```

Leave this terminal running. The API is on port 8000, dashboard on port 8501.

## Running an agentic extraction

Open Claude Code. Type:

> List the counties you can extract from, then extract a property using one of them.

Claude will:
1. Call `list_counties` and tell you which counties are available
2. Call `extract_property` with an address and county_code
3. Read back the PropertyRecord with confidence scores and routing decision

While that runs, watch the dashboard at http://localhost:8501. The job count climbs, charts populate, the recent-jobs table updates.

## Harder agentic demo

After a few extractions, try:

> List the last 5 jobs. For any with confidence below 80, fetch full details and tell me why each one was uncertain.

That's the agentic loop in action: Claude decides at runtime which tools to call based on what the previous tool returned.
