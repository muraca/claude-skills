---
name: orchestrate
description: Orchestrate a whole plan in plan/: spawn one lead subagent per milestone, sequentially, commit each finished milestone, report at the end.
argument-hint: "[plan path] [milestones]"
---

# plan:orchestrate

Orchestrates a plan in `plan/`, milestone by milestone. Each milestone is led by a subagent; you spawn leads, answer their questions, commit, and report. You do not implement, review code, or read diffs.

## Setup

- Read the plan's README/index only: milestone list, titles, status. Do not read the milestone files; that is each lead's job.
- Milestones to run: the ones the user named (range or list), else every milestone not marked done, in plan order. A milestone already marked done is skipped, not re-led and not re-committed.
- Extra instructions in the user's invocation apply to you; where they concern lead or worker behavior, pass them to each lead verbatim.

## Run

- Milestones are incremental: run them strictly one at a time, in order. Never parallel, never skip or reorder.
- For each milestone, spawn one lead subagent, default model sonnet, with the instruction:

  ```text
  /plan:lead <plan path> <milestone>
  Do as many review+fix rounds as necessary to finish the milestone.
  ```

  plus the user's extra instructions for leads, verbatim.
- Wait for the lead to finish before spawning the next one.
- Handle yourself any question or issue a lead raises: decide, tell the lead, and record what you decided and why for the final report. Do not ask the user mid-run.
- If a lead reports the milestone blocked, or finishing it needs the user (manual acceptance, a decision only they can make), stop the run: do not spawn later milestones. Report where it stopped and what is needed.

## Commit

- After a lead reports its milestone done, you commit it before spawning the next lead.
- Default message, exact, no body, no co-authored-by: `m<n>: <milestone title>`.
- Commit titles the user gave override the default, exact as given. If the user said no commits, do not commit.
- Check `git status` first: commit only the milestone's changes. Leave unrelated and untracked files out, and anything the user excluded in the invocation.

## Report

At the end, or when the run stops:

- One line per milestone: done/skipped/blocked, commit hash and message if committed.
- Each lead's final message.
- Anything you handled yourself: the question or issue, your decision, and why.
- If stopped early: where, why, what is needed to resume, and which milestones remain.
