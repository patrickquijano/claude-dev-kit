---
type: regex
pattern: '^(?=[^\n]*"parent_tool_use_id":null)\{"type":"assistant",[^\n]*?"type":"text","text":"(?:(?:[^"\\\n]|\\.)*?\\n)?Nested configs: (?:[^"\\\n]|\\.)*?\\nOpen: (?:[^"\\\n]|\\[^n])*(?:\\nNext: (?:[^"\\\n]|\\[^n])*)?\\nResult: '
flags: m
target: trace
---
