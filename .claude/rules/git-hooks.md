---
paths:
  - .husky/**
  - skills/setup-husky/assets/**
  - .commitlintrc.json
  - .gitattributes
---

# Git hooks

- Hook file (`.husky/<hook>`) POSIX `sh`: no shebang, no `husky.sh` sourcing (deprecated; newer Husky fail on it).
- `.py` follows `python.md` Scripts and MUST stay Windows-safe: no shell-only syntax. The stubs run `python3`; commitlint still runs through Node.
- Exit non-zero only in blocking hooks (e.g. `commit-msg`); `post-commit` can't block (git ignores its status), so it exits 0 except for an unexpected error, which prints one `cdk post-commit:` line and exits 1.
- `HUSKY=0`: see `git.md`.
- Canonical copies live in `skills/setup-husky/assets/`: `.husky/*.py` match them byte for byte, stubs differ only in path prefix; change both in the same commit.
- Verify: `python3 .husky/commit_msg.py <msg-file>` prints ✅/❌ lines; exit code matches result; and `cmp .husky/commit_msg.py skills/setup-husky/assets/commit_msg.py` (same for `post_commit.py`).
