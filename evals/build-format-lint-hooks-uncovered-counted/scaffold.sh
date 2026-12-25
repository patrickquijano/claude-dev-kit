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
mkdir -p "$(dirname todo.txt)"
cat > todo.txt <<'CASE_EOF'
todo
CASE_EOF
mkdir -p "$(dirname LICENSE)"
cat > LICENSE <<'CASE_EOF'
MIT
CASE_EOF
git init -q
git add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm seed
