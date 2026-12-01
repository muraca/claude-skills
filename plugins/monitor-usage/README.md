# monitor-usage

Lets Claude respect a usage limit on a long job: stop at x% of the session or week, or wait for the reset and then continue.

## Requirements
- macOS with the [Claude Usage](https://github.com/hamed-elfayome/Claude-Usage-Tracker) menu bar app, installed and running.
- `jq`.

## Use
Say it in plain words, in any language:
- "do all the tasks but stop at 80% of the session"
- "wait until the session resets, then run X"
- "stay under 60% weekly"

Claude reads the app's local snapshot (no network, no credentials) before each unit of work, and hands waits to a cheap subagent so the main session is not woken (and its cache rewritten) on the way.

## Limits
- The snapshot is only as fresh as the app's last refresh (about 10 minutes). If it is stale, Claude asks instead of guessing.
- It shows the account session, not what one conversation spent.
- Weekly waits over 6 hours are not held open: Claude proposes `/schedule` or `/loop`.
