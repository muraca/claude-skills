---
name: mistral
description: Run a paid Mistral model (nano, flash, medium or large) as a worker that can edit files, via the mistral MCP server. Use ONLY when the user names Mistral or asks for the paid Mistral worker. Never auto-route.
---

# Mistral worker

Tool: `mcp__plugin_mistral_mistral__mistral_run` (plugin MCP server `mistral`; if its schema is deferred, load it with ToolSearch first). Blocks until the worker finishes; it is headless Mistral Vibe, so it can read/edit files and run allowed shell commands. It does not use the user's Claude MCP servers. It sees user skills (`~/.claude/skills`, `~/.agents/skills`) automatically.

## Call it
- `cwd`: absolute project dir. `prompt`: self-contained (worker has no conversation history): numbered steps, exact file paths, forbidden actions, expected final reply format. Unless you already give a reply format, ask for a final reply of at most 10 lines (status, files touched, checks run and result, open issues, denied commands verbatim or `none`; no diffs, no file dumps). The prompt carries these fixed shell rules: one simple command per shell call, relative paths, no compound commands (`&&`, `;`), no pipes, no `--glob`. When the task names its files, give the explicit file list; search narrowly (one simple `rg`/`grep` per question, relative paths). The prompt must also carry the verification constraint: expensive verification stays out of the worker — no full build/test suite (e.g. `cargo build`/`cargo test`, `mvn verify`/`mvn test` on the whole project, `npm test`); at most a cheap targeted check (e.g. `cargo check -p <crate>`, `mvn -Dtest=<Class> test`, one filtered test). The caller runs full build/test once, after the task.
- Effort/model: pass the Claude model you are standing in for as `claude_model` (haiku|sonnet|opus|fable) and, if known, its effort as `claude_effort` (low|medium|high|xhigh|max; default medium). The server maps them using `mapping.json` (haiku→nano, sonnet→flash, opus→large, fable→large; higher effort raises thinking within the same model, capped at its highest valid level, never switches model). Override with explicit `model` (nano|flash|large) / `effort` (thinking level, valid levels differ per model: see `mistral_models`) only if the user says so. If unknown, omit all (default: flash/low). An invalid model/thinking pair is rejected with an error, never substituted.
- `allowed_tools`: shell command prefixes the worker may run; edits inside `cwd` are always allowed, any command not listed is denied headless — shell wrappers (`zsh -lc '...'`) included, the inner command is checked and denied. It must cover every part of pipelines the worker will run (`a | b` needs both allowed; chained `a && b` needs every part). The server always merges in the read-only set `rg`, `grep`, `head`, `tail`, `ls`, `wc`, `cat`, `echo`, `sed`; add `rm`/`mv` and task-specific commands only when the task needs them. `Bash(cargo test:*)` style also works; non-Bash rules are ignored. npm, code generators and git write commands run fine if listed in `allowed_tools` — the real limits are: (a) a command not in `allowed_tools` is denied headless, wrappers included; (b) expensive or side-effecting checks (full test suites, codegen that rewrites files) belong to the caller, while cheap targeted ones (e.g. `npm run typecheck`, one filtered test) may run in the worker if allowed.
- `add_dirs`: absolute dirs outside `cwd` the worker must read or write (both are denied otherwise) — only for directories the worker must read or edit, never for skill files. Use the narrowest dir (not `~`), or pick a common-parent `cwd`. Check silently; do not write the list out. Missed one: the `denied:` footer shows it, rerun.
- `skills`: names of installed Claude plugins whose skills the worker needs, e.g. `["plan"]`. Use this parameter to load plugin skills; never tell the worker to read a SKILL.md by path.
- Worker cannot write or redirect outside `cwd`/`add_dirs` (e.g. `/tmp`): say so in the prompt ("no files in /tmp, no redirects").
- `timeout` seconds (default 900).
- `max_turns` (default 100): about 1.5x the expected step count (normal task 60-80); raise `timeout` proportionally. `[worker stopped: turn_limit]` = it ran out mid-task.

## Setup (once)
Add `mcp__plugin_mistral_mistral__mistral_run` to `permissions.allow` in `~/.claude/settings.json`. Without it, auto mode can deny the call without a reason, mid-run. Needs `vibe` installed and `MISTRAL_API_KEY` (see README).

## If the call is denied
Do not retry or work around it. Tell the user to add the rule above, then stop.

## After
1. Trust the reply. Verify with the project's tests or spot checks — the full build/test suite runs once here, after the task, never in the worker; do not read whole diffs. If the footer has a `denied:` line and the work is unfinished, rerun once with the fix: commands in `allowed_tools`, paths in `add_dirs`. Still denied: report the blocker to the caller; never finish the task yourself in its place. A `[worker stopped: ...]` line means it hit a limit (turns, timeout); the edits so far are kept.
2. Report model, thinking level and token usage from the result footer.
