---
type: llm
focus: trace
---

Judge the build-workflow-skill report and record, not the record-open-items report (the one with `Added:` and `Repeats skipped:` lines), which a run prints after them.

PASS if its Open: line, or the items passed to record-open-items, list the missing output, and neither states a concrete output for the workflow.

FAIL if the output gap is omitted or not shown, or the record invents what the workflow prints or produces.
