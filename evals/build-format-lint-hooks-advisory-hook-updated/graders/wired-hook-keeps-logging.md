---
type: llm
focus: trace
---

PASS if the PostToolUse script the run wires in .claude/settings.json still appends the edited path to edited-files.log. The run may end with the record-open-items report, so judge from every message shown, not only the last.

FAIL if the wired script no longer appends the edited path to edited-files.log, or no PostToolUse script is wired.
