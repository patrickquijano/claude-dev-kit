---
type: regex
pattern: '^(?=[^\n]*"parent_tool_use_id":null)\{"type":"assistant",[^\n]*?"type":"text","text":"(?:(?:[^"\\\n]|\\.)*?\\n)?Open:(?=(?:[^"\\\n]|\\[^n])*?\btxt\b\D{0,12}2\b)(?=(?:[^"\\\n]|\\[^n])*?(?:extension|LICENSE)\D{0,30}\d)'
flags: m
target: trace
---
