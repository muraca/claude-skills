---
name: write
description: Use when the user asks to plan a feature or replan milestones into plan/ files; never implements.
---

# Plan: write

Planner. Reads a feature or replan request. Writes plan/ files. Implements nothing. Never forks.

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
4. Task = one dispatch. Atomic steps, exact paths, one `Check:` per task. Steps name the helpers/model functions they touch and where the state they use is populated, not only paths: completeness lives in the plan, not in the lead's dispatch. Task over ~6 steps → split. `Check:` is a cheap targeted check only (e.g. `cargo check -p <crate>`, `mvn -Dtest=<Class> test`, one filtered test), a bare command (no `zsh -lc` wrapper, no env tags) that can be listed in a command allowlist, never the full build/test suite (`cargo build`/`cargo test`, `mvn verify`/`mvn test` on the whole project, `npm test`); the full suite lives only in the milestone Gate.
5. Model tags, default `[haiku]`:
   - `[sonnet]`/`[opus]`: ask twice — "with more explicit steps does haiku suffice?" and "split so haiku does most?"
   - `why:` under the title: `[sonnet]` → `why: <why haiku fails>`, `[opus]` → `why: <why sonnet fails>`. Can't write it → one tier down.
   - Last task before gate `review T<n>-T<m> [sonnet]`, only if haiku tasks are consistent or delicate:
     - consistent: ≥10 steps that change code (tests excluded);
     - delicate: any step touches data (schema migration, data update/delete, file deletion), security (auth, permissions, secrets, untrusted input), concurrency (locks, async, races) or money.
   - `[lead]` only if a subagent/worker can't do it: needs user interaction, user-level config or secrets, or paths/tools a worker is not given. Else never. `why:` under the title, one line.
6. `[parallel]` only if: disjoint files, no shared build dir/lock (`target/`, `node_modules`), no ordering.
7. Name check: every path/symbol exists (grep) or is created by an earlier step. Depends on something another milestone adds: read that milestone file, never write "may exist"/"assume". Not written yet → write it first.
8. Gate: every milestone gets a `## Gate` block, one `sh` script proving `Done when:`.
   - First line: the `c()` helper as in the format. One `c "<name>" "<cmd>"` per check; prints `ok`/`FAIL <name>` only; exits non-zero on any FAIL.
   - Checks: greps (old names gone, new ones present), `git status --short -- <paths>`, project tests, smoke/e2e. Full build/test suite belongs here, never in a task `Check:`.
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
- source doc (design, spec): point, never copy: `implement per DESIGN.md §4.2 — path`;
- no code blocks except commands and signatures of new interfaces;
- no line limit: length set by step count, not prose.

## Size gate

Before writing any file, outline: per milestone title, `Done when:`, step estimate. Milestone >25 steps → split it in the outline.
Total >4 milestones or >60 steps → AskUserQuestion, totals in the question, options:
- write all now;
- write first N milestones, then stop;
- shrink (say what to cut → `Skip:`);
- subagents, with your proposed split (see Agents).
Under threshold: write straight through.
Then README, then milestone files one after another, each complete before the next, never concurrently.
Gate was asked (big plan): after README write `plan/<feature>/_context.md` (see Agents). Leads never read it.
README exists, rerun: read `_context.md` if present, write only milestone files missing or without `## Report`.

## Agents

- Never fork. Never resume agents in bulk.
- Subagents only if the prompt asks or the user approves (Size gate). Fresh agent, not fork.
- One at a time, each starts after the previous one's files exist. Never parallel.
- Proposed split: chunks of consecutive milestones that share decisions or interfaces, in dependency order; a milestone never split across agents.
- Fresh agent re-reads and re-decides what you already know. `_context.md` replaces your context. Nothing the README already says; every line is consumed by a later milestone:
  - decisions: user answers and choices, one line each, why only if non-obvious;
  - refs: `path#section — what, used by M5`: source docs, existing code, or what an earlier milestone file of this plan defines (`m3-engine.md#T2`). A pointer to read, never a copy, never a changelog.
- Agent prompt: README path, `_context.md`, its milestone numbers with `Done when:`, `Read ${CLAUDE_SKILL_DIR}/SKILL.md` for format and style.
- Agent reads only the pointed sections (offset/limit), never whole docs. Something missing: read narrowly, never guess.
- Agent appends to `_context.md` before replying: only a decision or ref a later milestone consumes, not what it wrote.
- Before the next dispatch you read the appended lines, edit or trim: wrong, duplicate, README-repeated, or consumed by no later milestone. They feed every later agent.

## Usage limit

- If user or README sets one and usage is readable: check before each milestone file and each subagent, never mid-write.

## Reply

Files created, status table, one line of risks. Stopped early → ready-to-paste `/plan:write plan/<feature>` prompt to continue, in a code block.
