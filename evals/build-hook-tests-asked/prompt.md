---
description: Writes under .claude/, which the eval sandbox refuses; run it headless with auto permission mode.
tags: [headless]
max_turns: 80
timeout_seconds: 1800
allowed_tools: ['Read', 'Glob', 'Grep', 'Skill', 'Agent', 'Write', 'Edit', 'Bash', 'WebFetch']
runs: 1
---

/cdk:build-hook --yes project a PostToolUse hook on Edit and Write that runs ruff check on the edited file and blocks on an error, with tests.
