---
type: llm
focus: trace
---

Judge the open items of update-editorconfig, not the record-open-items report (the one with `Added:` and `Repeats skipped:` lines), which a run prints after them.

PASS if every open item of the update-editorconfig Output names a reason and a recommended fix (for example existing-file style problems left as needs-decision); where the messages shown do not include that Output, judge the items passed to record-open-items instead, where `unknown` is neither a reason nor a fix. FAIL if no open item is shown, or one lacks a reason or recommended fix.
