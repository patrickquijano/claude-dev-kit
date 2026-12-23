#!/bin/sh
set -eu
mkdir -p "$(dirname Makefile)"
cat > Makefile <<'CASE_EOF'
build:
	@echo built

smoke:
	@echo ok

ship:
	@echo shipped
CASE_EOF
mkdir -p "$(dirname README.md)"
cat > README.md <<'CASE_EOF'
# demo
CASE_EOF
git init -q
git add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm seed
