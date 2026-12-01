# delegate

Hands mechanical, repetitive or well-isolated sub-tasks to low-cost or free worker models through [OpenCode](https://opencode.ai), instead of spending Claude tokens on them.

## Requirements
- OpenCode CLI installed and configured.
- `python3`, `jq`.

## Use
- `/delegate`, or ask for a mechanical task (run a script, rename a symbol, add docstrings, simple tests).
- Claude can also route plan sub-tasks to it when they match a profile.
- Profiles live in `skills/delegate/workers.json` (default: `free`, auto-selected free models, with a cooldown after rate limits).
- Workers have no conversation history: the prompt must be self-contained.
