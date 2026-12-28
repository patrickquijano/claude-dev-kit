---
type: tool_order
before:
  tool: Skill
  input_match: '"skill"\s*:\s*"(?:cdk:)?build-hook".*PostToolUse'
after:
  tool: Skill
  input_match: '"skill"\s*:\s*"(?:cdk:)?build-hook".*(?:[Ee]vent\W{0,6}Stop\b|(?:\b(?:[Cc]reate|[Aa]dd) (?:a|the|one)|\b[Ss]cope[.,:]|\b[Nn]eed: (?:a|the|one)) (?:new )?(?:project(?:-scope)? )?Stop hook\b)'
---
