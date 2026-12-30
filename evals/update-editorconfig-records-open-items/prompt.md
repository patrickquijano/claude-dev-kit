---
description: A skill that leaves open items ends by saving them as a checklist in the project's open/ folder in the Claude config directory. That folder is outside the eval workspace, so the eval sandbox refuses the write; run it headless with auto permission mode.
tags: [headless]
max_turns: 30
allowed_tools: [Read, Glob, Grep, Bash, Skill, Agent, Write, Edit]
---

/cdk:update-editorconfig
