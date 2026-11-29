---
name: delegate
description: Delegate mechanical, repetitive, or well-isolated execution sub-tasks to low-cost or free external worker models via OpenCode. Use whenever the user invokes /delegate, or asks to run a script or do a mechanical task. Trigger automatically during plan execution when a task matches one of the free worker profiles; paid profiles only when the user names them. Do not use it to sleep.
allowed-tools: Bash(python3 ${CLAUDE_SKILL_DIR}/run_worker.py*), Read, Glob, Grep
---

# External Worker Delegation (OpenCode)

Before manually executing a simple sub-task or spawning a Haiku subagent, check whether the task matches one of the configured worker profiles below.

## Available Profiles
!`jq -r '.profiles | to_entries[] | "- **\(.key)**\(if .value.manual then " (paid, manual only)" else "" end): \(.value.description)"' ${CLAUDE_SKILL_DIR}/workers.json`

## Routing Rules
1. **Select the right profile:** Match the current sub-task against the profile descriptions listed above. If the task requires complex architectural reasoning or touches many tightly coupled files, **do not delegate**—handle it directly or use a native Haiku subagent.
   - **Paid profiles (`manual`) are never picked automatically.** Use one only when the user names it (e.g. `/delegate deepseek-flash`). Then pass `--user-requested`.
   - Paid profiles need stricter prompts than the free one: numbered steps, exact file paths, explicit forbidden actions, the exact output format, and a self-check step the worker runs before replying.
2. **Write a self-contained prompt:** The external worker has no access to your conversation history. Include explicit instructions, exact target file paths, expected behavior, and output constraints. If the result must come back to you, ask the worker to reply with it as its direct response text.
3. **Invoke the wrapper script:**
   ```bash
   python3 ${CLAUDE_SKILL_DIR}/run_worker.py \
     --profile "<profile_name>" \
     --file "<path/to/file>" \
     --prompt "<complete self-contained instructions>" \
     [--user-requested]   # only for paid profiles, only when the user named them
  ```
  `--file` is optional and can be invoked multiple times, for multiple files.

Do not read run_worker.py. Invoke it with the flags shown; the usage is complete here.
