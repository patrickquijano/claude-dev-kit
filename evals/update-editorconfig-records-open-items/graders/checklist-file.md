---
type: regex
pattern: '^(?=[^\n]*"parent_tool_use_id":null)\{"type":"assistant",[^\n]*?"type":"text","text":"(?:(?:[^"\\\n]|\\.)*?\\n)?File: (?:[^"\\\n]|\\[^n])*(?:/|\\\\)projects(?:/|\\\\)[A-Za-z0-9_-]+(?:/|\\\\)open(?:/|\\\\)\d{14}\.md(?:\\n|")'
flags: m
target: trace
---
