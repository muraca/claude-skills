---
name: deepseek
description: Run a paid DeepSeek model (flash or pro) as a worker that can edit files, via the deepseek MCP server. Use ONLY when the user names DeepSeek or asks for the paid worker model. Never auto-route.
---

# DeepSeek worker

Tool: `mcp__deepseek__deepseek_run` (plugin MCP server `deepseek`). Blocks until the worker finishes; it is headless Claude Code running on DeepSeek, so it can read/edit files and uses the user's MCP servers and skills.

## Call it
- `cwd`: absolute project dir. `prompt`: self-contained (worker has no conversation history): numbered steps, exact file paths, forbidden actions, expected final reply format. Unless you already give a reply format, ask for a final reply of at most 10 lines (status, files touched, checks run and result, open issues; no diffs, no file dumps).
- Effort/model: pass the Claude model and effort you are standing in for as `claude_model` (haiku|sonnet|opus|fable) and `claude_effort` (low|medium|high|xhigh|max). The server maps them using `mapping.json`. Override with explicit `model` (flash|pro) / `effort` only if the user says so. If unknown, omit all (default: pro/medium).
- `allowed_tools`: edits are always allowed; anything else is denied headless unless listed, e.g. `["Bash(npm test:*)", "mcp__code-review-graph__*"]`.
- `mcp_config`: extra MCP config files/JSON for the worker. Needed when a server (e.g. code-review-graph) is registered only for another project; pair it with `allowed_tools` for that server. Servers at user/plugin scope are inherited automatically.
- `timeout`: seconds, default 900.

## After
1. Trust the reply. Verify with the project's tests, gate script or spot checks; do not read whole diffs. If the footer has a `denied:` line, rerun with those tools in `allowed_tools` if they were needed.
2. Report model, effort and token usage from the result footer.
