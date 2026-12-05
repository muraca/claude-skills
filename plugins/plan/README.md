# plan

Light planning workflow built to save tokens. Three skills, one plan format, no dependency on other plugins.

| Skill | Role |
|---|---|
| `plan:write` | Planner. Turns a feature into plan files. Implements nothing. |
| `plan:lead` | Leads exactly one milestone: dispatches tasks to subagents, runs the gate, writes the report, stops. |
| `plan:impl` | Subagent. Implements the tasks it is given, ticks each step as it finishes, replies in at most 10 lines. |

## Flow
1. `/plan:write` a feature. Output: `plan/<feature>/README.md` + `m<n>-<slug>.md` per milestone (or one `plan/<feature>.md`).
2. One fresh session per milestone: `/plan:lead plan/<feature> M1`. The lead ends by printing a prompt for the next lead.
3. Repeat until the table says `done`.

## Plan format, in short
- README: `Goal:`, `Constraints:`, optional project `Gate:`, `Skip:`, status table (one line per milestone, with a one-line report).
- Milestone: `Done when:`, tasks `## T<n> <title> [haiku|sonnet|opus]` (`[parallel]` to run together; `[lead]` = the lead does it itself, only when a worker cannot), steps as `- [ ]` checkboxes, a `Check:` per task, a `## Gate` shell block that proves the milestone, a `## Report`.
- Plans are written terse on purpose: every worker rereads them.

## Big plans
`plan:write` never forks. Over 4 milestones or 60 steps it shows an outline and asks first (write all / first N / shrink / sequential subagents). Writing a big plan costs a lot of output: set a usage limit in the prompt. An agent cannot report after a usage limit hits; rerun `/plan:write plan/<feature>` to write only the milestone files still missing or cut off. On the big-plan path the writer keeps `plan/<feature>/_context.md` (decisions and refs to what later milestones consume; no README content) so subagents and reruns do not re-read or re-decide; leads ignore it.

## Combine with other skills
Say it in the prompt when you run the lead, e.g. "stop at 80% of the session" (a usage-monitoring skill) or "delegate the tasks to <worker>" (a worker skill that accepts a Claude model). The tag of each task is passed as the Claude model.
