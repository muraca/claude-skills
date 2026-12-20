# claude-skills

Claude Code plugins for working with fewer tokens: plan, delegate, monitor usage.

| Plugin | What it does |
|---|---|
| [plan](plugins/plan) | Plan a feature, lead one milestone per session, implement tasks with subagents. |
| [deepseek](plugins/deepseek) | Paid DeepSeek models as file-editing workers via an MCP server. |
| [mistral](plugins/mistral) | Paid Mistral models as file-editing workers via an MCP server (Mistral Vibe). |
| [delegate](plugins/delegate) | Free or cheap workers via OpenCode for mechanical tasks. |
| [monitor-usage](plugins/monitor-usage) | Stop or wait on long jobs based on session and weekly usage (macOS). |

## Install
```
/plugin marketplace add muraca/claude-skills
/plugin install plan@muraca-skills
/plugin install deepseek@muraca-skills
/plugin install mistral@muraca-skills
/plugin install delegate@muraca-skills
/plugin install monitor-usage@muraca-skills
```
Restart Claude Code afterwards. Each plugin's README lists its requirements and setup.

The plugins are independent: install only what you need. They work together when you ask for it in the prompt (e.g. a plan lead told to delegate to DeepSeek and stop at 80% of the session).
