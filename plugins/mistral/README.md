# mistral

Runs a paid Mistral model (nano, flash, medium or large) as a worker that edits files. An MCP server starts headless [Mistral Vibe](https://docs.mistral.ai/vibe/code/cli/work-with-cli) (`vibe -p`) against the Mistral API.

## Requirements
- `vibe` and `python3` on PATH: `uv tool install --python 3.14 mistral-vibe`. The server also looks in `~/.local/bin` and `/opt/homebrew/bin`.
- Mistral API key: env `MISTRAL_API_KEY`, or macOS Keychain (service `mistral-api-key`).

## Setup
Add this to `permissions.allow` in `~/.claude/settings.json`. Without it, auto mode may deny the call without a reason.
```json
"mcp__plugin_mistral_mistral__mistral_run"
```

## Use
Only when you name Mistral ("delegate to Mistral"). Never auto-routed.
- Tool `mistral_run`: `prompt`, `cwd`, optional `claude_model` / `claude_effort` (mapped to a Mistral model and thinking level by `mapping.json`), `model` / `effort` overrides, `allowed_tools`, `add_dirs`, `skills`, `max_turns`, `timeout`.
- Tool `mistral_models`: lists models, their thinking levels and the mapping.
- Edits inside `cwd` and `add_dirs` are allowed. Shell commands must be listed in `allowed_tools` as command prefixes (`"python3"`, `"npm test"`); reads outside `cwd` need `add_dirs`.
- The reply ends with a footer: model, thinking level, wall seconds, step count, input/cached/output tokens (reasoning tokens only when `export.json` usage carries them; otherwise not reported), and a `denied: N (tool names)` line if commands were refused.
- Worker prompts keep expensive verification out of the worker: no full build/test suite (`cargo build`/`cargo test`, `mvn verify`/`mvn test` on the whole project, `npm test`); at most a cheap targeted check (`cargo check -p <crate>`, `mvn -Dtest=<Class> test`, one filtered test), output piped to `tail`. Full build/test and the gate belong to the lead, once, after the task.
- `allowed_tools` must cover every part of pipelines the worker runs; the server always merges in the read-only set `rg`, `grep`, `head`, `tail`, `ls`, `wc`, `cat`, `echo`, `sed` (add `rm`/`mv` only when the task needs them). A command not in `allowed_tools` is denied headless — shell wrappers (`zsh -lc '...'`) included, the inner command is checked. npm, code generators and git write commands run fine if listed; expensive or side-effecting checks (full test suites, codegen that rewrites files) belong to the lead, while cheap targeted ones (e.g. `npm run typecheck`, one filtered test) may run in the worker if allowed.
- `max_turns`: about 1.5x the expected step count (normal task 60-80), `timeout` proportional.
- Load plugin skills via the `skills` parameter; never tell the worker to read a SKILL.md by path. `add_dirs` is only for directories the worker must read or edit.

## Notes
- Models: `nano` = `mistral-5-0-nano` (cheapest), `flash` = `mistral-5-0-flash`, `medium` = `mistral-medium-latest`, `large` = `mistral-large-4-0`. Edit `mapping.json` to change them or the Claude model+effort mapping. Thinking levels differ per model.
- Cost is not computed: Vibe has no built-in Mistral prices.
- Skills: Vibe auto-loads `~/.agents/skills` (this is how Zed's Mistral agent sees skills), and the server adds `~/.claude/skills`. Skills of installed Claude plugins load when named in `skills` (e.g. `["plan", "ponytail"]`). Vibe also loads project `.agents/skills` and `.vibe/skills`.
- Unlike `deepseek`, the worker is Vibe, not Claude Code: no `mcp_config` (configure MCP servers for Vibe with `vibe mcp`).
