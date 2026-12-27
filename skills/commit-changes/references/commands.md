# Commands

| Name | Command | Purpose |
| --- | --- | --- |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) |
| `check-signing` | `python3 ${CLAUDE_SKILL_DIR}/scripts/check_signing.py` | JSON: `ok` or the failed signing checks (exit 1), run in the repo root; in a cloud session the failures come back as `warnings` with `ok: true` and `cloud: true` (exit 0) |
| `classify` | `python3 ${CLAUDE_SKILL_DIR}/scripts/classify_changes.py [--hints] [--paths <file>...]` | JSON: `path` small or analyzed, with reasons, run in the repo root |
| `staged-names` | `git diff --cached --name-only` | Staged files |
| `unstage` | `git restore --staged :/` | Unstage everything |
| `unstage-new` | `git reset -q -- :/` | Unstage in a repo with no commits, where `unstage` fails; files stay and no branch moves |
| `status` | `git status --porcelain=v1 -uall` | Changed and untracked files |
| `scratch` | `mktemp -d` | Temp dir for message and patches |
| `current-branch` | `git rev-parse --abbrev-ref HEAD` | Current branch name (preloaded in Context) |
| `short-head` | `git rev-parse --short HEAD` | Short sha for detached HEAD |
| `default-branch` | `git symbolic-ref --short refs/remotes/origin/HEAD` | Origin default branch |
| `diff-file` | `git diff HEAD -- <file>` | Hunks of a mixed file |
| `protected-gitlab` | `glab api --paginate projects/:id/protected_branches` | Protected branches (GitLab) |
| `protected-github` | `gh api repos/{owner}/{repo}/branches/{branch} --jq .protected` | `true` = branch is protected (GitHub) |
| `commitlint` | `npx --no-install commitlint --edit <scratch>/msg` | Lint one subject |
| `stage-files` | `git add -- <files>` | Stage whole files |
| `stage-patch` | `git apply --cached <scratch>/<n>.patch` | Stage split hunks |
| `commit` | `git commit -S -F <scratch>/msg` | Signed commit |
| `commit-cloud` | `git commit -F <scratch>/msg` | Unsigned commit: only when `check-signing` printed `cloud: true` and `commit` failed because there is no signing key |
| `verify-log` | `git log --format='%h %G? %s%n%b' -n <count>` | Signature, subject, and body per commit |
| `tree-status` | `git status` | Remaining changes |
| `origin-url` | `git remote get-url origin` | Origin exists |
