# Commands

| Name | Command | Purpose | MCP tool |
| --- | --- | --- | --- |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) | — |
| `root` | `git rev-parse --show-toplevel` | Repository root (preloaded in Context) | — |
| `current-branch` | `git rev-parse --abbrev-ref HEAD` | Current branch name (preloaded in Context) | — |
| `origin-url` | `git remote get-url origin` | Origin host | — |
| `pr-base` | `gh pr list --head <current> --state open --json baseRefName` | Open PR base (GitHub) | `mcp__plugin_github_github__list_pull_requests` |
| `mr-base` | `glab mr list --source-branch <current> -F json` | Open MR base (GitLab) | `mcp__plugin_gitlab_gitlab__list_merge_requests` |
| `default-branch` | `git symbolic-ref --short refs/remotes/origin/HEAD` | Origin default branch | — |
| `fetch` | `git fetch --prune origin` | Refresh remote refs | — |
| `merge-base` | `git merge-base <base> HEAD` | Range start | — |
| `latest-tag` | `git tag --list --merged HEAD --sort=-v:refname` | Latest reachable tag first | — |
| `base-changelog` | `git show <base>:<changelog path>` | Changelog on the base (released sections) | — |
| `tags` | `git tag --list` | All tags | — |
| `commits` | `git log --no-merges --format='%h %s' <range>` | Committed subjects | — |
| `last-50` | `git log --no-merges -n 50 --format=%H` | Newest 50 commit hashes; the last line is `<start>` | — |
| `committed-names` | `git diff --name-status <range>` | Committed file changes | — |
| `committed-stat` | `git diff --stat <range>` | Committed change sizes | — |
| `status` | `git status --porcelain=v1 -uall` | Working tree state | — |
| `staged-names` | `git diff --cached --name-status` | Staged file changes | — |
| `unstaged-names` | `git diff --name-status` | Unstaged file changes | — |
| `today` | `date +%F` | Today's date when the session context has none | — |
| `format-md` | `<repo Markdown formatter command> <changelog path>` | Repo-configured formatter; permission-prompted | — |
| `release-candidates` | `python3 ${CLAUDE_SKILL_DIR}/scripts/release_candidates.py candidates --latest <x.y.z or none> --types <Added,Removed,...[,breaking]>` | Patch, minor, major candidate versions as JSON; a CalVer latest gets the next date version instead | — |
| `check-changelog` | `python3 ${CLAUDE_SKILL_DIR}/scripts/check_changelog.py check --changelog <changelog path>` | Header, order, format, and link findings as JSON; exit 1 on findings | — |

## Cloud rows

In a cloud session (`printenv CLAUDE_CODE_REMOTE` prints `true`) the GitHub MCP tools are absent and `gh pr`, `gh issue`, `gh repo view`, and GraphQL fail with HTTP 403. Run the row below in place of the row of the same name, skip `auth` (`gh auth status` can report a working token as invalid), and use `repo-api` for the repo facts. The write rows are not in `allowed-tools`, so the permission prompt guards them.

| Name | Command | Purpose |
| --- | --- | --- |
| `pr-base` | `gh api -X GET repos/<owner>/<repo>/pulls -f head='<owner>:<current>' -f state=open --jq '.[0].base.ref'` | Open PR base (GitHub); empty = no open PR |
