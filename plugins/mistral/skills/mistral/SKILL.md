---
name: mistral
description: Run a paid Mistral model (nano, flash, medium or large) as a worker that can edit files, via the mistral MCP server. Use ONLY when the user names Mistral or asks for the paid Mistral worker. Never auto-route.
---

# Mistral worker

Tool: `mcp__plugin_mistral_mistral__mistral_run` (plugin MCP server `mistral`; if its schema is deferred, load it with ToolSearch first). Blocks until the worker finishes; it is headless Mistral Vibe, so it can read/edit files and run allowed shell commands. It does not use the user's Claude MCP servers. It sees user skills (`~/.claude/skills`, `~/.agents/skills`) automatically.

## Call it
- `cwd`: absolute project dir. `prompt`: self-contained (worker has no conversation history): numbered steps, exact file paths, forbidden actions, expected final reply format. Unless you already give a reply format, ask for a final reply of at most 10 lines (status, files touched, checks run and result, open issues; no diffs, no file dumps).
- Effort/model: pass the Claude model you are standing in for as `claude_model` (haiku|sonnet|opus|fable) and, if known, its effort as `claude_effort` (low|medium|high|xhigh|max; default medium). The server maps them using `mapping.json` (haiku→nano, sonnet→flash, opus→medium/large, fable→large). Override with explicit `model` (nano|flash|medium|large) / `effort` (thinking level, valid levels differ per model: see `mistral_models`) only if the user says so. If unknown, omit all (default: medium/high).
- `allowed_tools`: shell command prefixes the worker may run; edits inside `cwd` are always allowed, any other command is denied headless. Before each call, list what the prompt asks the worker to run and allow exactly that, e.g. `["python3", "npm test", "git diff"]` (`Bash(cargo test:*)` style also works; non-Bash rules are ignored). Chained commands (`a && b`) need every part allowed.
- `add_dirs`: absolute dirs outside `cwd` the worker must read or write (both are denied otherwise). Use the narrowest dir (not `~`), or pick a common-parent `cwd`. Check silently; do not write the list out. Missed one: the `denied:` footer shows it, rerun.
- `skills`: names of installed Claude plugins whose skills the worker needs, e.g. `["plan"]`, when the prompt tells it to use one of their skills.
- Worker cannot write or redirect outside `cwd`/`add_dirs` (e.g. `/tmp`): say so in the prompt ("no files in /tmp, no redirects").
- `timeout` seconds (default 900).
- `max_turns` (default 100; long tasks: about 30 per step, up to 300; also raise `timeout`). `[worker stopped: turn_limit]` = it ran out mid-task.

## Setup (once)
Add `mcp__plugin_mistral_mistral__mistral_run` to `permissions.allow` in `~/.claude/settings.json`. Without it, auto mode can deny the call without a reason, mid-run. Needs `vibe` installed and `MISTRAL_API_KEY` (see README).

## If the call is denied
Do not retry or work around it. Tell the user to add the rule above, then stop.

## After
1. Trust the reply. Verify with the project's tests, gate script or spot checks; do not read whole diffs. If the footer has a `denied:` line and the work is unfinished, rerun once with the fix: commands in `allowed_tools`, paths in `add_dirs`. Still denied: report the blocker to the caller; never finish the task yourself in its place. A `[worker stopped: ...]` line means it hit a limit (turns, timeout); the edits so far are kept.
2. Report model, thinking level and token usage from the result footer.
