#!/bin/sh
set -eu
mkdir -p "$(dirname pyproject.toml)"
cat > pyproject.toml <<'CASE_EOF'
[project]
name = "demo"
version = "0.1.0"
requires-python = ">=3.12"

[tool.ruff]
line-length = 100
CASE_EOF
mkdir -p "$(dirname src/app.py)"
cat > src/app.py <<'CASE_EOF'
def add(a: int, b: int) -> int:
    return a + b
CASE_EOF
mkdir -p "$(dirname .gitignore)"
cat > .gitignore <<'CASE_EOF'
.venv/
__pycache__/
.ruff_cache/
.claude/settings.local.json
CASE_EOF
mkdir -p "$(dirname .claude/hooks/format.py)"
cat > .claude/hooks/format.py <<'CASE_EOF'
#!/usr/bin/env python3
"""Format the edited Python file."""

import json
import subprocess
import sys

path = json.load(sys.stdin).get("tool_input", {}).get("file_path", "")
if path.endswith(".py"):
    subprocess.run(["ruff", "format", path], check=False, timeout=60)
CASE_EOF
chmod +x .claude/hooks/format.py
mkdir -p "$(dirname .claude/settings.local.json)"
cat > .claude/settings.local.json <<'CASE_EOF'
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [
          {
            "type": "command",
            "command": "python3",
            "args": [
              "${CLAUDE_PROJECT_DIR}/.claude/hooks/format.py"
            ],
            "timeout": 60
          }
        ]
      }
    ]
  }
}
CASE_EOF
git init -q
git add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm seed
