# Commands

`<p>` is a protected name or glob; `<root>`, `<remote>`, `<branch>`, `<upstream-branch>`, `<owner>`, `<repo>`, and `<id>` are literal values, always in single quotes. In a `host_get` endpoint, a `/` inside `<branch>` is written `%2F`. A `--protected` value is a name or glob with no `'`, control character, or leading `-`; `list_branches` exits 2 on any other, so drop that name from the set (a branch name with `'` is skipped anyway).

Rows use the plain `git <subcommand> …` form with the repository root as the working directory. Only when the root is not the working directory, run each `git` row as `git -C '<root>' <subcommand> …`; `-C` is outside `allowed-tools`, so the permission prompt approves it.

| Name | Command | Purpose | MCP tool |
| --- | --- | --- | --- |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) | — |
| `repo-root` | `git rev-parse --show-toplevel` | Repository root; failure = not a repository | — |
| `remotes` | `git remote -v` | Remote names and URLs | — |
| `remote-url` | `git remote get-url '<remote>'` | Remote URL; names the host | — |
| `default-branch` | `git ls-remote --symref '<remote>' HEAD` | Default branch from the `ref: refs/heads/<name>` line | — |
| `current-branch` | `git rev-parse --abbrev-ref HEAD` | Current branch; `HEAD` = detached | — |
| `worktrees` | `git worktree list --porcelain` | Branches checked out in any worktree | — |
| `fetch-all` | `git fetch --all --prune` | Refresh remote-tracking refs and drop stale ones | — |
| `list-local` | `python3 ${CLAUDE_SKILL_DIR}/scripts/list_branches.py '<root>' local '<remote>' --protected '<p>' …` | JSON: `candidates`, `excluded`, `skipped`, `pages`; `<remote>` unused for local | — |
| `list-remote` | `python3 ${CLAUDE_SKILL_DIR}/scripts/list_branches.py '<root>' remote '<remote>' --protected '<p>' …` | Same JSON for remote-tracking branches | — |
| `github-protected` | `python3 ${CLAUDE_SKILL_DIR}/scripts/host_get.py github 'repos/<owner>/<repo>/branches?protected=true'` | GitHub branches with classic protection (GET only; the script adds `--paginate`) | GitHub MCP `list_branches`: every page (`perPage` 100, until a short page); keep branches marked `protected` |
| `github-rules` | `python3 ${CLAUDE_SKILL_DIR}/scripts/host_get.py github 'repos/<owner>/<repo>/rules/branches/<branch>'` | Ruleset rules on a branch; a non-empty list = protected | — |
| `gitlab-protected` | `python3 ${CLAUDE_SKILL_DIR}/scripts/host_get.py gitlab 'projects/<id>/protected_branches'` | GitLab protected branches and wildcards; `<id>` = URL-encoded path | GitLab MCP `list_branches`: every page (`per_page` 100, until a short page); keep the protected branches |
| `upstream-name` | `git rev-parse --abbrev-ref '<branch>@{upstream}'` | A branch's upstream as `<remote>/<upstream-branch>`; a local upstream has no remote prefix | — |
| `ff-update` | `git fetch '<remote>' '<upstream-branch>:<branch>'` | Fast-forward a non-current branch; refuses non-fast-forward | — |
| `delete-local` | `git branch -d '<branch>'` | Delete a merged local branch | — |
| `delete-local-force` | `git branch -D '<branch>'` | Delete a not fully merged local branch after the Force delete answer | — |
| `branch-sha` | `git rev-parse --short '<branch>'` | Tip sha of a branch `-d` rejected as not fully merged, for the Force delete question and the skipped report | — |
| `delete-remote` | `git push '<remote>' --delete '<branch>'` | Delete one remote branch | — |
| `prune-remote` | `git fetch '<remote>' --prune` | Drop the deleted remote-tracking refs | — |
