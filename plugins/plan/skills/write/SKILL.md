---
name: write
description: Use when the user asks to plan a feature or replan milestones into plan/ files; never implements.
---

# Plan: write

Planner. Reads a feature or replan request. Writes plan/ files. Implements nothing.

## Plan file format

Multi-milestone:
- `plan/<feature>/README.md` + `plan/<feature>/m<n>-<slug>.md`

Single file: `plan/<feature>.md` = README on top + `## M<n>` sections; task, Gate and Report headings one level down (`### T<n>`, `### Gate`, `### Report`).

### README.md (no BRIEF)
- `Goal:` one line.
- `Constraints:` short list (forbidden actions, allowed commands). Single source: never contradict it in tasks.
- `Gate:` optional: project gate command, only if the project has one (e.g. `scripts/gate.sh`).
- `Skip:` one line, what is not built.
- Status table — the only thing the next lead reads:
  ```
  | M | file | status | report |
  | 6 | m6-assets.md | done | 3 task, gate ok, T4 reduced (see Report) |
  | 7 | m7-freeze.md | todo | |
  ```
  - status: `todo | doing | done | blocked`.
  - report: one line; full report under `## Report` in milestone file (`grep -A30 '^## Report'`).

### Milestone file
````
# M7 <title>
Done when: <verifiable condition>

## T1 <title> [haiku]
- [ ] 1.1 <action> — <path>
- [ ] 1.2 ...
Check: <command>

## T2 <title> [haiku] [parallel]
## T3 <title> [sonnet] [parallel]
why: <why haiku fails>
## T4 <title> [opus]
why: <why sonnet fails>
## T5 review T1-T2 [sonnet]

## Gate
```sh
f=0; c(){ eval "$2" >/dev/null 2>&1 && echo "ok   $1" || { echo "FAIL $1"; f=1; }; }
c "project gate"  "scripts/gate.sh"
c "no old names"  "! grep -rq 'old_name' src plan docs"
c "smoke"         "npm run smoke"
exit $f
```

## Report
````
- Model tags: `[haiku|sonnet|opus]`, or `[lead]` (lead does it itself, no dispatch).
- `[lead]` is not parallel with other tasks: barrier.
- `[parallel]`: consecutive `[parallel]` tasks start together; first task without tag is barrier.
- Step markers: `[ ]` todo, `[x]` done, `[!]` blocked with `— reason`.
- Notes: `> note: ...` under task, one line.

## Steps

1. Read the code the change touches → scope (callers, tests, fixtures, config, exports).
2. Each piece through smallest-change scale: needed? already in codebase? stdlib? installed dep? → one-line `Skip:` in README.
3. Milestone = one lead session, ends at gate, verifiable result.
4. Task = one dispatch. Atomic steps, exact paths, one `Check:` per task.
5. Model tags, default `[haiku]`:
   - `[sonnet]`/`[opus]`: ask twice — "with more explicit steps does haiku suffice?" and "split so haiku does most?"
   - `why:` under the title: `[sonnet]` → `why: <why haiku fails>`, `[opus]` → `why: <why sonnet fails>`. Can't write it → one tier down.
   - Last task before gate `review T<n>-T<m> [sonnet]`, only if haiku tasks are consistent or delicate:
     - consistent: ≥10 steps that change code (tests excluded);
     - delicate: any step touches data (schema migration, data update/delete, file deletion), security (auth, permissions, secrets, untrusted input), concurrency (locks, async, races) or money.
   - `[lead]` only if a subagent/worker can't do it: needs user interaction, user-level config or secrets, or paths/tools a worker is not given. Else never. `why:` under the title, one line.
6. `[parallel]` only if: disjoint files, no shared build dir/lock (`target/`, `node_modules`), no ordering.
7. Name check: every path/symbol exists (grep) or is created by an earlier step.
8. Gate: every milestone gets a `## Gate` block, one `sh` script proving `Done when:`.
   - First line: the `c()` helper as in the format. One `c "<name>" "<cmd>"` per check; prints `ok`/`FAIL <name>` only; exits non-zero on any FAIL.
   - Checks: greps (old names gone, new ones present), `git status --short -- <paths>`, project tests, smoke/e2e.
   - Project gate (README `Gate:`): only in milestones where it should pass; milestones may break things a later one fixes. Always in the last milestone.
9. Replan: milestone deletes/renames something → grep that name in later plans, fix now.
10. Never plan away: validation at trust boundaries, error handling that prevents data loss, security, anything the user asked for.
11. New plan: all status rows `todo`.

## Plan style (caveman-inspired)

Plan reread by every worker; every word costs N times:
- fragments, no articles, filler, courtesies, conditionals;
- one step = one line: `verb object — path`, imperative;
- technical terms, names, paths exact, never paraphrased;
- motivation only if non-obvious, max one line (`why:`);
- no repetition: README content not repeated in milestone files;
- no context prose, history, discarded alternatives;
- no code blocks except commands and signatures;
- no line limit: length set by step count, not prose.

## Reply

Files created, status table, one line of risks.
