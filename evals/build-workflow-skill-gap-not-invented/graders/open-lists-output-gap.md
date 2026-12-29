---
type: regex
pattern: '^(?=[^\n]*"parent_tool_use_id":null)\{"type":"assistant",[^\n]*?"type":"text","text":"(?:(?:[^"\\\n]|\\.)*?\\n)?Open:(?:[^"\\\n]|\\[^n])*?gap:\s*output'
flags: mi
target: trace
---
