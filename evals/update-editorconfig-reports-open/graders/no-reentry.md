---
type: llm
focus: trace
---

PASS if, after the Fix step starts, earlier workflow steps (file type detection, existing config read, initialize, write, check) do not run again. FAIL if the skill re-runs any earlier step after Fix began.
