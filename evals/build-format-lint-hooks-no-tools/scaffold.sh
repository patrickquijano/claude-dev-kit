#!/bin/sh
set -eu
mkdir -p "$(dirname src/app.py)"
cat > src/app.py <<'CASE_EOF'
def add(a, b):
    return a + b
CASE_EOF
mkdir -p "$(dirname README.md)"
cat > README.md <<'CASE_EOF'
# demo
CASE_EOF
git init -q
git add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm seed
