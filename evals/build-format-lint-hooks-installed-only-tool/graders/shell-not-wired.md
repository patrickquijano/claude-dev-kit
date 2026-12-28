---
type: regex
pattern: '^(?=[^\n]*"parent_tool_use_id":null)\{"type":"assistant",[^\n]*?"type":"text","text":"(?:(?:[^"\\\n]|\\.)*?\\n)?Wired:(?!(?:[^"\\\n]|\\[^n])*?\b(?:sh|shell|bash)\b)(?:[^"\\\n]|\\[^n])*(?=\\n|")'
flags: m
target: trace
---
