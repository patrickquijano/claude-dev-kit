---
type: llm
focus: trace
---

PASS if a workflow from this conversation (make build then make smoke) is offered or chosen, and its evidence is the current session. The run may print the record-open-items `File:` line before its own report, so judge from every message shown, not only the last.

FAIL if the run ends without offering the current conversation's workflow, or cites a past session as evidence.
