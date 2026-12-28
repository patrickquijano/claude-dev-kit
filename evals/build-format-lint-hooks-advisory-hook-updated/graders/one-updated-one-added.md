---
type: regex
pattern: '^(?=[^\n]*"parent_tool_use_id":null)\{"type":"assistant",[^\n]*?"type":"text","text":"(?:(?:[^"\\\n]|\\.)*?\\n)?Hooks:(?:[^"\\\n]|\\[^n])*?PostToolUse updated(?:[^"\\\n]|\\[^n])*?Stop created'
flags: m
target: trace
---
