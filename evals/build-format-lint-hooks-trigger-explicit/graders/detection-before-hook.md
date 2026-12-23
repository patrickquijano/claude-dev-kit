---
type: tool_order
before:
  tool: Bash
  input_match: 'ls-files'
after:
  tool: Skill
  input_match: '"skill"\s*:\s*"(?:cdk:)?build-hook"'
---
