---
description: Writes under .claude/, which the eval sandbox refuses; run it headless with auto permission mode. Run with --no-session-persistence, so no transcript folder exists.
tags: [headless]
max_turns: 80
timeout_seconds: 1800
allowed_tools: ['Read', 'Glob', 'Grep', 'Skill', 'Agent', 'Write', 'Edit', 'Bash', 'WebFetch']
runs: 1
---

Run `make build` and then `make smoke`, and do that pair three times in this conversation. Then turn that repeated workflow into a skill. --yes project
