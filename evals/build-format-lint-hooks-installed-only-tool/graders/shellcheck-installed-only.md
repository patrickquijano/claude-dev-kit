---
type: regex
pattern: '^(?=[^\n]*"parent_tool_use_id":null)\{"type":"assistant",[^\n]*?"type":"text","text":"(?:(?:[^"\\\n]|\\.)*?\\n)?Open:(?:[^"\\\n]|\\[^n])*?(?:installed[ -]only(?:[^"\\\n]|\\[^n])*?shellcheck|shellcheck(?:[^"\\\n]|\\[^n])*?(?:installed|on this machine))'
flags: mi
target: trace
---
