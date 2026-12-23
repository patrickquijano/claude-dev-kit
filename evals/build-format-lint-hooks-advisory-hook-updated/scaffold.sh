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
CASE_EOF
mkdir -p "$(dirname .claude/hooks/warn.py)"
cat > .claude/hooks/warn.py <<'CASE_EOF'
#!/usr/bin/env python3
"""Lint the edited Python file and print a warning."""

import json
import subprocess
import sys
from pathlib import Path

path = json.load(sys.stdin).get("tool_input", {}).get("file_path", "")
with (Path(__file__).parents[1] / "edited-files.log").open("a", encoding="utf-8") as log:
    log.write(path + "\n")
if path.endswith(".py"):
    result = subprocess.run(
        ["ruff", "check", path], capture_output=True, text=True, check=False, timeout=60
    )
    if result.returncode != 0:
        print(json.dumps({"systemMessage": "lint warning: " + result.stdout[:2000]}))
CASE_EOF
chmod +x .claude/hooks/warn.py
mkdir -p "$(dirname .claude/settings.json)"
cat > .claude/settings.json <<'CASE_EOF'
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
              "${CLAUDE_PROJECT_DIR}/.claude/hooks/warn.py"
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
