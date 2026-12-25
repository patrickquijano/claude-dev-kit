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
mkdir -p "$(dirname notes.txt)"
cat > notes.txt <<'CASE_EOF'
note
CASE_EOF
mkdir -p "$(dirname LICENSE)"
cat > LICENSE <<'CASE_EOF'
MIT
CASE_EOF
mkdir -p "$(dirname .claude/hooks/quality.py)"
cat > .claude/hooks/quality.py <<'CASE_EOF'
#!/usr/bin/env python3
"""Format then lint the edited Python file, or the whole repo on Stop."""

import json
import os
import subprocess
import sys

data = json.load(sys.stdin)
root = os.path.realpath(os.environ["CLAUDE_PROJECT_DIR"])
if data.get("permission_mode") == "plan":
    sys.exit(0)
target = root
if data.get("hook_event_name") == "PostToolUse":
    target = os.path.realpath(data.get("tool_input", {}).get("file_path", ""))
    ignored = (
        subprocess.run(["git", "-C", root, "check-ignore", "-q", target], check=False).returncode
        == 0
    )
    inside = target.startswith(root + os.sep) and os.path.isfile(target)
    if not inside or not target.endswith(".py") or ignored:
        sys.exit(0)
for command in (
    ["ruff", "format", "--force-exclude", target],
    ["ruff", "check", "--force-exclude", target],
):
    result = subprocess.run(
        command, cwd=root, capture_output=True, text=True, check=False, timeout=60
    )
    if result.returncode != 0:
        output = (result.stdout + result.stderr)[:4000]
        report = f"{' '.join(command)} failed:\n{output}\nFix the cause; do not disable a rule."
        if data.get("stop_hook_active"):
            print(json.dumps({"systemMessage": report}))
            sys.exit(0)
        print(report, file=sys.stderr)
        sys.exit(2)
CASE_EOF
chmod +x .claude/hooks/quality.py
mkdir -p "$(dirname .claude/settings.json)"
cat > .claude/settings.json <<'CASE_EOF'
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|Write|MultiEdit",
        "hooks": [
          {
            "type": "command",
            "command": "python3",
            "args": [
              "${CLAUDE_PROJECT_DIR}/.claude/hooks/quality.py"
            ],
            "timeout": 60
          }
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3",
            "args": [
              "${CLAUDE_PROJECT_DIR}/.claude/hooks/quality.py"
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
