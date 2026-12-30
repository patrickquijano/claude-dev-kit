# Commands

`<owner>`, `<repo>`, `<n>`, `<sha>`, `<base>`, `<base sha>`, `<list path>`, `<rule path>`, `<file>`, `<ref>`, `<merge sha>`, `<method>` are literal values from Pre-flight, Resolve, and the pre-merge questions. `<method>` is `squash`, `merge`, or `rebase`. MCP first; the Command is the fallback. A `<ref>`, `<head>`, `<base>`, or `<branch>` value goes into a command only when it matches `^[A-Za-z0-9._/+-]+$`, has no `..`, and does not start with `-`, and it is single-quoted; otherwise the row is not run, the branch is kept, and it is listed under `Open:` (`pr-for-branch` follows `SKILL.md` step 2 instead).

| Name | Command | Purpose | MCP tool |
| --- | --- | --- | --- |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) | — |
| `auth-status` | `gh auth status` | Before the first `gh` row; failure → tell the user to `gh auth login` | — |
| `origin` | `git remote get-url origin` | Host check, must be `github.com` | — |
| `branch` | `git branch --show-current` | Current branch for the branch match | — |
| `self` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py user --jq .login` | Login of the user | `mcp__plugin_github_github__get_me` (`login`) |
| `pr-for-branch` | `gh pr view '<branch>' --repo <owner>/<repo> --json number,url,state` | Open PR whose head is the current branch; error = no match | `mcp__plugin_github_github__list_pull_requests` (`head=<owner>:<branch>`, `state=open`) |
| `pr-get` | `gh pr view <n> --repo <owner>/<repo> --json number,url,state,isDraft,author,baseRefName,baseRefOid,headRefName,headRefOid,isCrossRepository,headRepositoryOwner` | Author, state, draft, head SHA, base, base SHA, head ref | `mcp__plugin_github_github__pull_request_read` (`get`) |
| `reviews` | `gh pr view <n> --repo <owner>/<repo> --json reviews` | Review states, with `authorAssociation` and `commit.oid`; MCP lacks one → run the Command | `mcp__plugin_github_github__pull_request_read` (`get_reviews`) |
| `pr-gaps` | `gh pr view <n> --repo <owner>/<repo> --json mergeable,mergeStateStatus,reviewDecision,headRefOid` | Fields MCP `get` lacks | — |
| `checks-required` | `gh pr checks <n> --repo <owner>/<repo> --required --json name,state,bucket` | Required-checks-only filter (MCP gap) | — |
| `checks-all` | `gh pr checks <n> --repo <owner>/<repo> --json name,state,bucket` | Checks gate: every check on the head. Exit 8 means pending checks, and a "no checks reported" error means none | — |
| `changed-paths` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py 'repos/<owner>/<repo>/pulls/<n>/files?per_page=100' --jq '.[] \| .filename, (.previous_filename // empty)'` | Owners gate: every changed path and the old path of a rename. GitHub lists at most 3,000 files; a list that long is not readable | — |
| `owner-list` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py 'repos/<owner>/<repo>/contents/<list path>?ref=<base sha>'` | Owners gate: one of the four owner-list paths in `gates.md`, at the base SHA; a 404 means try the next one | — |
| `rule-at-base` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py 'repos/<owner>/<repo>/contents/<rule path>?ref=<base sha>'` | Approval waiver: the rule file on the base branch: `CLAUDE.md`, `.claude/CLAUDE.md`, `AGENTS.md`, or `.claude/rules/<name>.md`; a 404 means no waiver | — |
| `review-threads` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py graphql review-threads <owner> <repo> <n>` | Threads gate: resolved state, first comment, and last author; `hasNextPage` true means more pages | — |
| `permission` | `gh repo view <owner>/<repo> --json viewerPermission` | The user's permission, `ADMIN` needed for bypass | `mcp__plugin_github_github__list_repository_collaborators` (`role_name`) |
| `merge-methods` | `gh repo view <owner>/<repo> --json squashMergeAllowed,mergeCommitAllowed,rebaseMergeAllowed,deleteBranchOnMerge,defaultBranchRef` | Allowed merge methods, host delete-on-merge setting, default branch (`defaultBranchRef.name`) | — |
| `rules` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py 'repos/<owner>/<repo>/rules/branches/<base>'` | Ruleset blockers; empty or 404 = none | — |
| `dependents` | `—` | Open PRs that use the head ref as their base | `mcp__plugin_github_github__list_pull_requests` (`base=<ref>`, `state=open`) |
| `merge-mcp` | `—` | Write: standard merge with Keep branch | `mcp__plugin_github_github__merge_pull_request` (`merge_method`, `expectedHeadSha`) |
| `merge-gh` | `gh pr merge <n> --repo <owner>/<repo> --<method> [--delete-branch] --match-head-commit <sha>` | Write: standard merge fallback, or with Delete branch (MCP gap) | — |
| `merge-admin` | `gh pr merge <n> --repo <owner>/<repo> --<method> --admin [--delete-branch] --match-head-commit <sha>` | Write: bypass merge (MCP gap) | — |
| `merge-commit` | `gh pr view <n> --repo <owner>/<repo> --json state,mergeCommit` | Merged state and merge commit SHA | `mcp__plugin_github_github__pull_request_read` (`get`) |
| `scratch-dir` | `mktemp -d '<scratchpad>/cdk.XXXXXX'`, or `mktemp -d` when the session has no scratchpad or its path holds `'` or a newline | A new folder for this run's scratch files; `<file>` is a path inside it | — |
| `late-review-post` | `gh api repos/<owner>/<repo>/issues/<n>/comments -X POST -F body=@<file>` | Write: the one comment of an emergency merge (`gates.md` `## Emergency merge`); not in `allowed-tools`, so it prompts | `mcp__plugin_github_github__add_issue_comment` |
| `merge-parents` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py repos/<owner>/<repo>/commits/<merge sha> --jq '.parents \| length'` | Parent count of the merge commit | `mcp__plugin_github_github__get_commit` (parents of the SHA) |
| `branch-exists` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py 'repos/<owner>/<repo>/branches/<ref>'` | Head ref still present (200) or gone (404). A 404 is the success answer "branch gone" (`gh_get.py` exits 1 with an HTTP 404 line), not an error or a stop | — |

## Cloud rows

In a cloud session (`printenv CLAUDE_CODE_REMOTE` prints `true`) the GitHub MCP tools are absent and `gh pr`, `gh issue`, `gh repo view`, and GraphQL fail with HTTP 403. Run the row below in place of the row of the same name, skip `auth-status` (`gh auth status` can report a working token as invalid), and use `repo-api` for the repo facts. The write rows are not in `allowed-tools`, so the permission prompt guards them.

| Name | Command | Purpose |
| --- | --- | --- |
| `repo-api` | `gh api repos/<owner>/<repo> --jq '{private,default_branch,permissions,allow_squash_merge,allow_merge_commit,allow_rebase_merge,delete_branch_on_merge}'` | Repo facts; a failure means no access |
| `pr-for-branch` | `gh api -X GET repos/<owner>/<repo>/pulls -f head='<owner>:<branch>' -f state=open` | Open PR for the branch; empty array = no match |
| `pr-get` | `gh api repos/<owner>/<repo>/pulls/<n>` | `state`, `draft`, `user.login`, `base.ref`, `base.sha`, `head.ref`, `head.sha`, `head.repo.full_name` (cross-repo when it differs from `base.repo.full_name`), `mergeable`, `mergeable_state` |
| `reviews` | `gh api --paginate repos/<owner>/<repo>/pulls/<n>/reviews` | Review states: `user.login`, `user.type`, `state`, `commit_id`, `author_association` |
| `checks-all` | `gh api --paginate 'repos/<owner>/<repo>/commits/<head sha>/check-runs?per_page=100'` and `gh api repos/<owner>/<repo>/commits/<head sha>/status` | Checks gate: a run passes with `conclusion` `success`, `neutral`, or `skipped`; a run not `completed` is pending; each entry of `statuses` must be `success` |
| `review-threads` | `gh api repos/<owner>/<repo>/pulls/<n>/ccr/review_threads` | Threads gate: resolved state and comments of each thread |
| `checks-required` | `gh api repos/<owner>/<repo>/commits/<head sha>/check-runs` | Check results: `conclusion` per run; required-only filtering is unavailable, so treat `mergeable_state` `blocked` as required checks or reviews missing |
| `dependents` | `gh api -X GET repos/<owner>/<repo>/pulls -f base='<ref>' -f state=open` | Open PRs that use the head ref as their base; an empty array = none |
| `merge-gh` | `gh api -X PUT repos/<owner>/<repo>/pulls/<n>/merge -f merge_method=<method> -f sha=<sha>` | Write: standard merge; the host refuses a stale `sha` |
| `delete-branch` | `gh api -X DELETE 'repos/<owner>/<repo>/git/refs/heads/<head>'` | Write: delete the head branch after a merge, when the user chose Delete branch |
| `merge-admin` | `—` | Admin bypass has no REST route: stop with `Stopped: <step>: admin bypass is unavailable in a cloud session` |
| `merge-commit` | `gh api repos/<owner>/<repo>/pulls/<n> --jq '{merged,merge_commit_sha}'` | Merged state and merge commit SHA |
