# Commands

| Name | Command | Purpose |
| --- | --- | --- |
| `cloud` | `printenv CLAUDE_CODE_REMOTE` | `true` = a Claude cloud session: no push; empty or a failure = not cloud |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) |
| `inside-work-tree` | `git rev-parse --is-inside-work-tree` | Fails outside a git repo |
| `status` | `git status` | Shows rebase, merge, cherry-pick, revert |
| `origin-url` | `git remote get-url origin` | Succeeds when origin exists (preloaded in Context) |
| `staged-files` | `git diff --cached --name-only` | Staged file names |
| `unstage` | `git restore --staged :/` | Unstage everything |
| `current-branch` | `git rev-parse --abbrev-ref HEAD` | Branch name; `HEAD` = detached (preloaded in Context) |
| `short-head` | `git rev-parse --short HEAD` | Short sha for detached HEAD, and before and after `fast-forward` |
| `origin-head` | `git symbolic-ref --short refs/remotes/origin/HEAD` | Default branch ref |
| `verify-ref` | `git rev-parse --verify --quiet <ref>` | Ref resolves |
| `verify-full-ref` | `git show-ref --verify --quiet <full ref>` | Full ref resolves |
| `unique-commits` | `git rev-list --count <base>..HEAD` | Commits unique to the branch |
| `refs-with-head` | `git for-each-ref --count=1 --format='%(refname)' --contains HEAD refs/heads refs/remotes refs/tags` | One branch or tag that contains HEAD; empty = HEAD's commits are on none |
| `fetch` | `git fetch --prune origin` | Update origin's refs and drop those of branches deleted there; changes no local branch or file |
| `behind-ahead` | `git rev-list --left-right --count 'HEAD...refs/remotes/origin/<branch>'` | Two counts: commits only on HEAD (ahead), then commits only on origin (behind) |
| `fast-forward` | `git merge --ff-only --no-autostash --no-overwrite-ignore 'refs/remotes/origin/<branch>'` | Write: move the checked-out branch to origin's tip; a refusal changes nothing, and an ignored local file (such as `.env`) is never overwritten |
| `changes` | `git status --porcelain=v1 -uall` | Uncommitted changes |
| `free-name` | `python3 ${CLAUDE_SKILL_DIR}/scripts/branch_name.py --name <name> [--no-remote]` | JSON: a valid, free name or an error code (exit 1) |
| `commit-log` | `git log --format='%h %s%n%b%x1e' <base>..HEAD` | Unique commits (inline analysis only) |
| `diff-stat` | `git diff --stat` | Unstaged change summary (inline analysis only) |
| `diff-cached-stat` | `git diff --cached --stat` | Staged change summary (inline analysis only) |
| `switch` | `git switch -c <name>` | Create and switch to the branch |
| `switch-existing` | `git switch --no-overwrite-ignore '<branch>'` | Write: switch to an existing local branch; refuses to overwrite an ignored local file |
| `switch-track` | `git switch --no-overwrite-ignore --track 'origin/<branch>'` | Write: create the local copy of a branch that is only on origin, and switch to it; refuses to overwrite an ignored local file |
| `push` | `git push -u origin <name>` | Push and set upstream |
