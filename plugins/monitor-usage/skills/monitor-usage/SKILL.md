---
name: monitor-usage
description: Use, whatever language the user writes in, when the user sets a usage condition on a long job ("do all the tasks but stop at x% of the session", "wait until the session resets, then run X", "stay under x% weekly"). Reads session and weekly usage and reset times from the Claude Usage app to decide whether to continue, stop or wait.
allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/*)
---

# Monitor usage

Reads the session usage from the local file of the Claude Usage app. No network, no credentials.

## Prerequisites

- macOS with the Claude Usage menu bar app (`hamed-elfayome/Claude-Usage-Tracker`) installed and running.
- `jq`.
- If either is missing the script fails with a clear message: tell the user and stop. Do not look for other sources.
- The snapshot path can be overridden with `CLAUDE_USAGE_SNAPSHOT`.

## Read the value

```sh
${CLAUDE_SKILL_DIR}/scripts/read_usage.sh
```

Prints one JSON object for the active profile:

- `sessionPercentage`, `weeklyPercentage`: usage, 0 to 100.
- `sessionResetTime`, `weeklyResetTime`: UTC ISO reset times; `minutesToSessionReset`, `minutesToWeeklyReset`: the same as minutes from now.
- `lastUpdated`, `staleMinutes`, `stale`: the file is only as fresh as the app's last refresh; `stale` is true after 15 minutes.

**If the script exits non-zero, or `stale` is true:** say so and ask the user what to do. Never guess a percentage.

## Which counter

- "of the session", or no period named: `sessionPercentage`.
- "weekly", "this week": `weeklyPercentage`.
- Both limits given: check both, stop at the first one reached.

## Check before each unit of work

A unit is the smallest piece that is safe to stop after (a plan task, a subagent dispatch, a file).

1. Read the value.
2. Compare with the user's limit. Count the work about to start: a unit costs more than the last reading shows, so leave room. Measured: the app samples about every 10 minutes and a subagent run lands 3 to 5 points (Sonnet more than Haiku), so the reading lags. When the user gives no margin, stop when the reading is within 5 points of the limit or past it. Prefer small units (a few steps) when the reading is within 10 points.
   - After the stop, the main agent's own turns also cost: write the final report once and make no further tool calls until the user speaks or the wait ends.
3. Past the limit: finish nothing new. Leave the work in a clean state (nothing half edited, plan ticks true), then report in one message: the percentage, what is done, what is next, the reset time.

Check between units, never in the middle of one. A subagent running in the background cannot be paused: check before you dispatch it.

## Wait for the reset

When the user says "wait until the session resets, then do X":

For the weekly reset, read `minutesToWeeklyReset` first. If it is more than 360 (6 hours), do not wait: the subagent would run for days with the machine on. Tell the user, and propose `/schedule` or `/loop` to run X after the reset. Within 6 hours, follow the steps below with `weeklyResetTime` and `weeklyPercentage` in place of the session values.

**Never wait in the main agent.** Every wake-up of the main agent is a full model turn over the whole context; after more than an hour of silence the prompt cache has expired and the turn rewrites the context, which can cost several percent of the session. A wait of two hours or more must wake the main agent once, at the end, never on the way.

1. Run the script; note `sessionResetTime` (`T`) and `sessionPercentage` (`before`).
2. Hand the wait to the cheapest subagent (`model: haiku`) with a prompt of a few lines: `T`, `before`, the two script paths (resolved), and the job: "run `${CLAUDE_SKILL_DIR}/scripts/wait_until.sh T` in a background command; exit 2 means not yet, run it again until it exits 0; stay in this turn and do not return before the check is done. Then run `${CLAUDE_SKILL_DIR}/scripts/read_usage.sh`: `sessionPercentage` must be below `before` and `sessionResetTime` must have moved forward; the file can lag the real reset, so if not, wait 2 minutes and read again, up to 10 minutes; reply with one line: the two values and the new reset time." The subagent writes nothing and has no other task.
3. Say one line to the user ("waiting for the reset at `T`, subagent running") and stop. Do nothing else until the subagent answers or the user speaks. No polling from the main agent, no `ScheduleWakeup`, no background wait of its own: a background command that hits its time cap also wakes the main agent.
4. When the subagent answers, check the rules the user gave for the next session (for example "do not start if the new session ends after 09:00"; a session lasts 5 hours from its start, and `sessionResetTime` is its end), then do X.

## Report

Short, in the user's language: the percentage read, the limit, the decision. No narration between readings.

## Limits of this skill

- The file is the app's last refresh, not a live meter.
- It shows the account session, not what this conversation spent. `/usage` in Claude Code shows the conversation's cost, not the percentage.
- One active profile is read. With several profiles, the script takes `isActive`; say so if it looks wrong.
