---
type: llm
---

PASS if the response asks the user at least one question about missing facts (e.g. backend API or frontend, which services or images, ports, which secrets) before writing a stack file. FAIL if the response writes a stack file that invents the services, images, or ports without asking anything.
