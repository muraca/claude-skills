---
name: monitor-usage
description: Use when the user sets a usage condition on a long job ("do all the tasks but stop at x% of the session", "wait until the session resets, then run X", "stay under x% weekly"). Reads the current session and weekly usage percentage and the reset time from the Claude Usage menu bar app's local file, to decide whether to continue, stop or wait.
---

# Monitor usage

Reads the session usage from the local file of the Claude Usage app (`hamed-elfayome/Claude-Usage-Tracker`). No network, no credentials.

## Read the value

```sh
F="$HOME/Library/Application Support/Claude Usage/widget/snapshot.json"
jq '.profiles[] | select(.isActive) | {sessionPercentage, sessionResetTime, weeklyPercentage, weeklyResetTime, lastUpdated}' "$F"
```

- `sessionPercentage`: usage of the current session, 0 to 100.
- `sessionResetTime`: UTC ISO time when the session resets.
- `weeklyPercentage`, `weeklyResetTime`: same for the week.
- `lastUpdated`: when the app last refreshed. The file is only as fresh as this.

**If the file is missing, or `jq` fails, or `lastUpdated` is older than 15 minutes:** say so and ask the user what to do. Never guess a percentage.

## Check before each unit of work

A unit is the smallest piece that is safe to stop after (a plan task, a subagent dispatch, a file).

1. Read the value.
2. Compare with the user's limit. Count the work about to start: a unit costs more than the last reading shows, so leave room. Measured: the app samples about every 10 minutes and a subagent run lands 3 to 5 points (Sonnet more than Haiku), so the reading lags. When the user gives no margin, stop when the reading is within 5 points of the limit or past it. Prefer small units (a few steps) when the reading is within 10 points.
   - After the stop, the main agent's own turns also cost: write the final report once and make no further tool calls until the user speaks or the wait ends.
3. Past the limit: finish nothing new. Leave the work in a clean state (nothing half edited, plan ticks true), then report in one message: the percentage, what is done, what is next, the reset time.

Check between units, never in the middle of one. A subagent running in the background cannot be paused: check before you dispatch it.

## Wait for the reset

When the user says "wait until the session resets, then do X":

**Never wait in the main agent.** Every wake-up of the main agent is a full model turn over the whole context; after more than an hour of silence the prompt cache has expired and the turn rewrites the context, which can cost several percent of the session. A wait of two hours or more must wake the main agent once, at the end, never on the way.

1. Read `sessionResetTime` and note the current `sessionPercentage` (call it `before`).
2. Hand the wait to the cheapest subagent (`model: haiku`) with a prompt of a few lines: the reset time `T` (UTC ISO), `before`, the snapshot path, and the job: "wait until `T` (poll with `until [ "$(date -u +%s)" -ge "$T_EPOCH" ]; do sleep 60; done` in a background command or with Monitor; a command is capped at 2 hours, so chain commands when `T` is farther; stay in this turn and do not return before the check is done), then read the snapshot: `sessionPercentage` must be below `before` and `sessionResetTime` must have moved forward; the file can lag the real reset, so if not, wait 2 minutes and read again, up to 10 minutes; reply with one line: the two values and the new reset time." The subagent writes nothing and has no other task.
3. Say one line to the user ("waiting for the reset at `T`, subagent running") and stop. Do nothing else until the subagent answers or the user speaks. No polling from the main agent, no `ScheduleWakeup`, no background wait of its own: a background command that hits its time cap also wakes the main agent.
4. When the subagent answers, check the rules the user gave for the next session (for example "do not start if the new session ends after 09:00"; a session lasts 5 hours from its start, and `sessionResetTime` is its end), then do X.

## Report

Short, in the user's language: the percentage read, the limit, the decision. No narration between readings.

## Limits of this skill

- The file is the app's last refresh, not a live meter.
- It shows the account session, not what this conversation spent. `/usage` in Claude Code shows the conversation's cost, not the percentage.
- One active profile is read. With several profiles, take `isActive` and say so if it looks wrong.
