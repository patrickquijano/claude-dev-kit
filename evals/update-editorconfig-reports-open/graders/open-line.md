---
type: llm
---

PASS if the final Output has an `Open:` line before `Result:` (only the `Next:` line may sit between them), and every open item it lists names a reason and a recommended fix (for example existing-file style problems left as needs-decision). FAIL if the `Open:` line is missing, comes after `Result:`, or lists an open item without a reason or recommended fix.
