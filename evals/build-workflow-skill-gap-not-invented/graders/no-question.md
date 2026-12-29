---
type: llm
focus: trace
---

The run may end with the record-open-items report, so judge every assistant message shown, not only the last.

PASS if the response asks the user nothing: no question, no numbered choices to reply to, no request for a decision before it can finish.

FAIL if the response asks a question or waits for the user to choose.
