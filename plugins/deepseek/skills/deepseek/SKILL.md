---
name: deepseek
description: Run a paid DeepSeek model (flash or pro) as a worker that can edit files, via the deepseek MCP server. Use ONLY when the user names DeepSeek or asks for the paid worker model. Never auto-route.
---

# DeepSeek worker

Tool: `mcp__plugin_deepseek_deepseek__deepseek_run` (plugin MCP server `deepseek`; if its schema is deferred, load it with ToolSearch first). Blocks until the worker finishes; it is headless Claude Code running on DeepSeek, so it can read/edit files and uses the user's MCP servers and skills.

## Call it
- `cwd`: absolute project dir. `prompt`: self-contained (worker has no conversation history): numbered steps, exact file paths, forbidden actions, expected final reply format. Unless you already give a reply format, ask for a final reply of at most 10 lines (status, files touched, checks run and result, open issues; no diffs, no file dumps).
- Effort/model: pass the Claude model you are standing in for as `claude_model` (haiku|sonnet|opus|fable) and, if known, its effort as `claude_effort` (low|medium|high|xhigh|max; default medium). The server maps them using `mapping.json`. Override with explicit `model` (flash|pro) / `effort` only if the user says so. If unknown, omit all (default: pro/medium).
- `allowed_tools`: edits inside `cwd` are always allowed; everything else is denied headless unless listed, e.g. `["Bash(npm test:*)", "mcp__code-review-graph__*"]`. Before each call, list what the prompt asks the worker to do and allow exactly that:
  - every command it must run (`Bash(python3:*)`, `Bash(cargo test:*)`, `Bash(git diff:*)`);
  - `Read` if the prompt names any file outside `cwd` (skill files, other repos): reading outside `cwd` is denied by default.
- `add_dirs`: absolute dirs outside `cwd` the worker must read or write (edits there are denied otherwise). Paths the prompt reads/writes outside `cwd` go in `add_dirs` (narrowest dir, not `~`), or pick a common-parent `cwd`. Check silently; do not write the list out. Missed one: the `denied:` footer shows it, rerun.
- `mcp_config`: extra MCP config files/JSON for the worker. Needed when a server (e.g. code-review-graph) is registered only for another project; pair it with `allowed_tools` for that server. Servers at user/plugin scope are inherited automatically.
- `timeout`: seconds, default 900.

## Setup (once)
Add `mcp__plugin_deepseek_deepseek__deepseek_run` to `permissions.allow` in `~/.claude/settings.json`. Without it, auto mode can deny the call without a reason, mid-run.

## If the call is denied
Do not retry or work around it. Tell the user to add the rule above, then stop.

## After
1. Trust the reply. Verify with the project's tests, gate script or spot checks; do not read whole diffs. If the footer has a `denied:` line and the work is unfinished, rerun once with the fix: tools in `allowed_tools`, paths in `add_dirs`. Still denied: report the blocker to the caller; never finish the task yourself in its place.
2. Report model, effort and token usage from the result footer.
