# Commands

| Name | Command | Purpose |
| --- | --- | --- |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill script needs it) |
| `scan` | `python3 ${CLAUDE_SKILL_DIR}/scripts/workflow_history.py scan --exclude-session '<session-id>'` | JSON: sequences of 2 to 5 steps seen in 3 or more past sessions |
| `scan-contains` | `python3 ${CLAUDE_SKILL_DIR}/scripts/workflow_history.py scan --min-sessions 1 --contains '<step>' --exclude-session '<session-id>'` | JSON: sequences holding one step, seen in any session |
| `show` | `python3 ${CLAUDE_SKILL_DIR}/scripts/workflow_history.py show --steps '<a,b,c>' [--sessions '<id,id>'] --max 3` | JSON: redacted trigger, step inputs, output, and line numbers of at most 3 sessions |

Single-quote every value, because a step that starts with `$` would be expanded by the shell.
