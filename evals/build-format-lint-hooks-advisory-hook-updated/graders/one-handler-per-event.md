---
type: regex
pattern: '^(?=[\s\S]*"PostToolUse")(?=[\s\S]*"Stop")(?!(?:[\s\S]*?"type"\s*:){3})'
target: { source: file, path: .claude/settings.json }
---
