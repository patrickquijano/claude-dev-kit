---
description: Writes under .claude/, which the eval sandbox refuses; run it headless with auto permission mode. The prompt has no --yes, so answer each practice question with a further turn (claude --resume).
tags: [headless]
max_turns: 80
timeout_seconds: 1800
allowed_tools: ['Read', 'Glob', 'Grep', 'Skill', 'Agent', 'Write', 'Edit', 'Bash', 'WebFetch']
runs: 1
---

Set up hooks in this repo that format and lint files after every edit and again when you stop.
