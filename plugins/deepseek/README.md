# deepseek

Runs a paid DeepSeek model (flash or pro) as a worker that edits files. An MCP server starts headless Claude Code against DeepSeek's Anthropic-compatible API.

## Requirements
- `claude` CLI and `python3` on PATH.
- DeepSeek API key: env `DEEPSEEK_API_KEY`, or macOS Keychain (service `deepseek-api-key`).

## Setup
Add this to `permissions.allow` in `~/.claude/settings.json`. Without it, auto mode may deny the call without a reason.
```json
"mcp__plugin_deepseek_deepseek__deepseek_run"
```

## Use
Only when you name DeepSeek ("delegate to DeepSeek"). Never auto-routed.
- Tool `deepseek_run`: `prompt`, `cwd`, optional `claude_model` / `claude_effort` (mapped to a DeepSeek model and effort by `mapping.json`), `allowed_tools`, `add_dirs`, `mcp_config`, `timeout`.
- Tool `deepseek_models`: lists models and the mapping.
- Edits inside `cwd` and `add_dirs` are allowed; any other tool (shell commands, reads outside `cwd`/`add_dirs`) must be listed in `allowed_tools`.
- The reply ends with a footer: model, effort, tokens, and a `denied:` line if tools were refused.

## Notes
- Cost is not computed (Claude's cost field uses Anthropic prices).
- Edit `mapping.json` to change which DeepSeek model and effort stand in for each Claude model and effort.
