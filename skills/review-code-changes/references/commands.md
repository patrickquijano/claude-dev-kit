# Commands

`<scratch>` is the `scratch` value that `scope` prints; `<paths>` is a file listing one path per line.

| Name | Command | Purpose |
| --- | --- | --- |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) |
| `root` | `git rev-parse --show-toplevel` | Repo root (preloaded in Context) |
| `status` | `git status --porcelain=v1` | Changed paths (preloaded in Context) |
| `scope` | `python3 ${CLAUDE_SKILL_DIR}/scripts/diff_manifest.py scope --root <root> [--since <commit>]` | Manifest JSON and scratch files; `--since` (a full commit sha from valid review state) diffs against that commit when it is an ancestor of HEAD |
| `branch` | `git branch --show-current` | Current branch for the review state; empty on a detached HEAD |
| `verify` | `python3 ${CLAUDE_SKILL_DIR}/scripts/diff_manifest.py verify --root <root> --scratch <scratch> --paths <paths>` | Edit-scope check: `ok` false → safety stop |
| `snapshot` | `python3 ${CLAUDE_SKILL_DIR}/scripts/diff_manifest.py snapshot --root <root> --scratch <scratch> --paths <paths>` | Copy the planned files before a fix |
| `commits` | `git log --format=%B --no-merges -n 50 <base>..HEAD` | Commit messages for the intent source; `<base>` is the `base` that `scope` prints |
| `delta` | `python3 ${CLAUDE_SKILL_DIR}/scripts/diff_manifest.py delta --root <root> --scratch <scratch> --paths <paths> --round <n>` | Diff snapshot vs working tree; writes `delta-<n>.*` |
