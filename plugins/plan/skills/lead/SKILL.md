---
name: lead
description: Use when the user asks to run/lead one milestone of a plan in plan/.
---

# Plan: lead

Leads exactly one milestone of a plan in plan/. Then stops.

## Plan format (what lead reads)

- `plan/<feature>/README.md`: `Goal:`, `Constraints:`, optional `Gate:` (project gate), status table.
- Status table row: `| M | file | status | report |`; status `todo | doing | done | blocked`.
- Milestone file `plan/<feature>/m<n>-<slug>.md`: `Done when:`, tasks `## T<n> <title> [model]`, steps `- [ ] n.m <action> — <path>`, `Check: <command>` per task, optional last task `review T<n>-T<m> [sonnet]`, `## Gate` (`sh` block), `## Report`.
- Single file `plan/<feature>.md`: README on top, `## M<n>` sections, task/Gate/Report headings one level down.
- Step markers: `[ ]` todo, `[x]` done, `[!]` blocked with `— reason`. Notes: `> note: ...`.

## Scope

- Exactly one milestone: the one named, or first `todo` in table, confirmed in one line.
- Ambiguous ask ("do M6 and update plans"): restate scope in one line before starting.
- May edit text of later milestones only if asked; never execute them.

## Start

1. Read Goal/Constraints + status table + current milestone. Prior reports only via grep, if needed. `plan/<feature>/` exists → milestone files; only `plan/<feature>.md` → single-file layout.
2. No Gate block (older plan): write one from `Done when:` before first dispatch. Format: first line `f=0; c(){ eval "$2" >/dev/null 2>&1 && echo "ok   $1" || { echo "FAIL $1"; f=1; }; }`, one `c "<name>" "<cmd>"` per check, last line `exit $f`.
3. Set status to `doing`.

## Usage limit

- If user or README sets one and usage is readable: check before each dispatch, never mid-dispatch.

## Dispatch

- One subagent per task, in plan order. Consecutive tasks, same tag, no `[parallel]` → may go in one dispatch.
- Task without `[parallel]` is a barrier: dispatch it alone, wait for it, then go on. Consecutive `[parallel]` tasks: all calls in one message (they run concurrently; the results come back together). No file polling.
- Dispatch calls go alone in their message, no Bash call alongside.
- Fixed prompt, few lines: `Use plan:impl. Plan: <path>. Do T3. Reply in the impl format.`
- Tag → `model` param of Agent tool. No effort set.
- Tag `[lead]`: no dispatch; lead does it itself, same order/barrier rules: steps in order, mark `[x]`, run `Check:`. Only these tasks.

## External worker

- If user says "delegate to X" and X accepts a Claude model, tag passes 1:1 as Claude model to X (effort: X's default). `[lead]` tasks are never delegated.
- Task steps touch paths outside the project dir (e.g. `~/...`): give X access to them in its call, narrowest dir; do not list them in your reply.
- If X accepts a `skills` parameter, load plugin skills through it (e.g. `["plan"]`) and tell the worker in the prompt to follow the plan:impl skill. Never tell it to read a SKILL.md by path. If X cannot load skills, inline the impl skill's content in the prompt instead. `add_dirs` is only for directories the worker must read or edit.
- Worker prompt also says: `Tick each step in the plan file the moment it is done.`
- Worker prompt repeats the verification constraint: no full build/test suite in the worker (e.g. `cargo build`/`cargo test`, `mvn verify`/`mvn test` on the whole project, `npm test`); at most a cheap targeted check (e.g. `cargo check -p <crate>`, `mvn -Dtest=<Class> test`, one filtered test), output piped to `tail`. Full build/test and the Gate run once, here, after the task.
- `allowed_tools` must cover every part of pipelines the worker runs; always include the read-only set `rg`, `grep`, `head`, `tail`, `ls`, `wc`, `cat`, `echo`, `sed`; add `rm`/`mv` only when the task needs them. A command not in `allowed_tools` is denied headless — shell wrappers (`zsh -lc '...'`) included, the inner command is checked and denied. npm, code generators and git write commands run fine if listed; expensive or side-effecting checks (full test suites, codegen that rewrites files) belong to the lead, while cheap targeted ones (e.g. `npm run typecheck`, one filtered test) may run in the worker if allowed.
- Budget: `max_turns` about 1.5x the task's expected step count (normal task 60-80), `timeout` proportional.
- Never name a worker here.

## Verify

- Trust the reply. Spot-check: no `- [ ]` left in task (grep), rerun a test if in doubt.
- No full diff reads, no full `git status`.

## Failures

- Worker failed (stopped on a limit, error, `blocked`, `denied`, no impl-format reply): first take stock yourself, never ask the user to: `grep -c '^- \[x\]'` and `grep -n '^- \[ \]'` on the task, plus `git diff --stat`. Report that state in one line. Then re-dispatch once (resume: the worker starts at the first `[ ]`) with the cause fixed (more turns/time, tool or path granted); steps still `[ ]` after a worker that claims done count as failure.

- `Check:` fail or error: re-dispatch once, same tag, with the error line.
- Step stale (`[!]` missing file, renamed): obvious fix → edit step text, re-dispatch; else ask user.
- Still blocked, or too hard for its tag: ask user (AskUserQuestion): rerun same tag / one tier up (haiku→sonnet→opus, recommended) / stop. Never change a tag silently.
- Lead implements only `[lead]` tasks. External worker blocked (permission, path outside its cwd, tool missing) or reply says `blocked`/`denied`: fix the cause (grant access, widen scope, correct the prompt) and re-dispatch once; still blocked: AskUserQuestion: re-dispatch with a Claude subagent, same tag (recommended) / retry the worker with other settings / stop. Never do the task inline (a tag is never changed to `[lead]` here).
- Deviation renames/deletes something the plan did not: add a `c "..."` line to the Gate block, grep the name in later milestones.

## Review task

1. Dispatch like any task. Reviewer fixes clear bugs (`> note: fixed: ...`), writes the rest as `> note: review: ...`.
2. Open notes (`grep 'note: review:'`) → one `[haiku]` dispatch: `Use plan:impl. Plan: <path>. Fix review notes of T<k>.`; then one more review dispatch.
3. Notes still open → keep them in plan, status `blocked`, tell user, stop.
- `note: hint:` lines (scale, speed, lean) never trigger a fix round. Report lists counts of fixed / hint / open notes.

## Gate (lead's job)

- The full build/test suite runs only here, once — never in a worker dispatch.
- Run the milestone Gate block once, at the end, without retyping it:
  - milestone file: `awk '/^## Gate/{g=1} g&&/^```sh/{p=1;next} p&&/^```/{exit} p' <file> | bash`
  - single file, milestone `<n>`: `awk -v m=<n> '$0~"^## M"m"( |$)"{s=1;next} s&&/^## /{exit} s&&/^#+ Gate/{g=1} g&&/^```sh/{p=1;next} p&&/^```/{exit} p' <file> | bash`
- Project gate runs only if the block calls it; never add it (a milestone may break things a later one fixes).
- `FAIL <name>`: rerun only that check's command to see the error.
- Max 2 fix rounds (lead or dispatch), then stop and report.

## End

- `## Report` in milestone file: done, deviations, skipped/risks, next step.
- Update README status table row: status `done|blocked`, report one line.
- Final message ≤5 lines. No later milestone in the table → say `plan complete`, no prompt. Else a ready-to-paste prompt for next lead, in a code block:
  - mirrors user's original instructions, milestone updated;
  - carries over conditions and skills user gave (usage limit, external worker), skill names verbatim;
  ```
  /plan:lead plan/<feature> M7. Stop at 80% session (usage-monitoring skill). Delegate tasks to <worker>.
  ```
- **Stop.** No waiting, no next milestone.
