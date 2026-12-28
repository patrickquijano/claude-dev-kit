---
type: regex
pattern: '^(?=[^\n]*"parent_tool_use_id":null)\{"type":"assistant",[^\n]*?"type":"text","text":"(?:(?:[^"\\\n]|\\.)*?\\n)?Open:(?=(?:[^"\\\n]|\\[^n])*?\btxt\b\D{0,12}1\b)(?=(?:[^"\\\n]|\\[^n])*?(?:extension|LICENSE))'
flags: m
target: trace
---
