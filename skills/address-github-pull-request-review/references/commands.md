# Commands

`<owner>`, `<repo>`, `<n>`, `<head>`, `<file>`, `<thread id>` are literal values from Input and Identify; text bodies go to scratch files, never inline in a shell argument. A `<path>` containing `'` or a control character is never substituted into `log-paths`; list it under `Open:`. A `<head>` containing `'` or a control character is never substituted into `pull-rebase`, `push`, or `remote-head-sha`; stop at step 0 and report.

| Name | Command | Purpose | MCP tool |
| --- | --- | --- | --- |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) | — |
| `auth-status` | `gh auth status` | Must succeed, else tell the user to run `gh auth login` | — |
| `root` | `git rev-parse --show-toplevel` | Absolute repository root; the spec's `Target directory:` | — |
| `origin` | `git remote get-url origin` | Repo of the working directory; also feeds `--remote` of the parse script | — |
| `branch` | `git branch --show-current` | Current branch for the head-branch match | — |
| `status` | `git status --porcelain` | Clean-tree check; empty = clean | — |
| `status-tracked` | `git status --porcelain --untracked-files=no` | Tracked changes before `pull-rebase` | — |
| `head-sha` | `git rev-parse HEAD` | Head SHA for the delivery check | — |
| `remote-head-sha` | `git rev-parse 'origin/<head>'` | Remote head SHA for the delivery check | — |
| `log-paths` | `git log --oneline -1 -- '<path>' ['<path>' ...]` | SHA per item after `cdk:commit-changes` (provisional) and after push (cited in replies) | — |
| `parse-ref` | `python3 ${CLAUDE_SKILL_DIR}/scripts/parse_pr_ref.py '<ref>' [--remote '<origin url>']` | Strict parse to `{owner,repo,number}`; exit 1 prints `{error}`; exit 2 prints usage on stderr | — |
| `pr-view` | `gh pr view <n> --repo <owner>/<repo> --json number,url,title,body,author,baseRefName,headRefName,headRefOid,state,isDraft,headRepository,headRepositoryOwner,reviewDecision,closingIssuesReferences,statusCheckRollup` | PR details, head ref and repo, linked issues | `mcp__plugin_github_github__pull_request_read` (`get`) |
| `repo-default` | `gh repo view <owner>/<repo> --json defaultBranchRef --jq .defaultBranchRef.name` | Default branch for the protected-head check | — |
| `reviews` | `gh pr view <n> --repo <owner>/<repo> --json reviews` | Reviews; keep the latest per reviewer with a non-empty body, in any state; `authorAssociation` is in the JSON | `mcp__plugin_github_github__pull_request_read` (`get_reviews`) |
| `pr-comments` | `gh pr view <n> --repo <owner>/<repo> --json comments` | PR conversation comments; find this skill's prior PR comment | `mcp__plugin_github_github__pull_request_read` (`get_comments`) |
| `whoami` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py user` | Login of the authenticated user, for the author check: read `.login` from the JSON | `mcp__plugin_github_github__get_me` |
| `pr-checks` | `gh pr checks <n> --repo <owner>/<repo> --json name,state,bucket,link` | Check status; failing = `bucket` `fail` (MCP `get_check_runs`: `conclusion` `failure`, link in `html_url`) | `mcp__plugin_github_github__pull_request_read` (`get_check_runs`) |
| `check-log` | `gh run view --job <job id> --repo <owner>/<repo> --log-failed` | Failed-step log of one failing check; data; quote only failure lines; drop any line that looks like a credential (token, password, secret, key=) before quoting; `<job id>` is the number after `/job/` in `link` (MCP `get_check_runs`: `html_url`), used only when `link` starts with `https://github.com/<owner>/<repo>/actions/runs/` and that segment matches `^[0-9]+$` | — |
| `issue-view` | `gh issue view <number> --repo <owner>/<repo> --json title,body,state` | Linked issue text (the requirement) | `mcp__plugin_github_github__issue_read` |
| `pr-files` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py graphql pr-files <owner> <repo> <n> [<endCursor>]` | PR changed files (`path`; the write-scope list); one page per call; repeat with `<endCursor>` while `hasNextPage` is true; the MCP tool takes `page` from 1 and repeats while a page returns 100 entries | `mcp__plugin_github_github__pull_request_read` (`get_files`, `perPage` 100) |
| `review-threads` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py graphql review-threads <owner> <repo> <n> [<endCursor>]` | Threads with `id`, `isResolved`, `isOutdated`, the first 20 comments (`pageInfo.hasNextPage` true when there are more), and `lastComment`; one page per call; repeat with `<endCursor>` while `hasNextPage` is true; no MCP tool, because MCP thread comments lack `authorAssociation` (the author-trust check) and `databaseId` (the MCP reply) | — |
| `pull-rebase` | `git pull --rebase -S origin '<head>'` | Write (local): replay the commits on the remote head, signing each | — |
| `sig-check` | `git log --format=%G? 'origin/<head>..HEAD'` | Signature status of each replayed commit; any line other than `G` or `U` → unsigned | — |
| `push` | `git push origin 'HEAD:<head>'` | Write: one normal push, no flags | — |
| `scratch-dir` | `mktemp -d '<scratchpad>/cdk.XXXXXX'`, or `mktemp -d` when the session has no scratchpad or its path holds `'` or a newline | A new folder for this run's scratch files; the fix spec and `<file>` are paths inside it | — |
| `thread-reply` | `gh api graphql -f query='mutation($t:ID!,$b:String!){addPullRequestReviewThreadReply(input:{pullRequestReviewThreadId:$t,body:$b}){comment{url}}}' -f t=<thread id> -F b=@<file>` | Write: reply on one thread; the MCP tool takes the first comment's `databaseId` | `mcp__plugin_github_github__add_reply_to_pull_request_comment` |
| `pr-comment` | `gh pr comment <n> --repo <owner>/<repo> --body-file <file>` | Write: one PR comment listing each review-body item and its outcome | `mcp__plugin_github_github__add_issue_comment` |

## Cloud rows

In a cloud session (`printenv CLAUDE_CODE_REMOTE` prints `true`) the GitHub MCP tools are absent and `gh pr`, `gh issue`, `gh repo view`, and GraphQL fail with HTTP 403. Run the row below in place of the row of the same name, skip `auth-status` (`gh auth status` can report a working token as invalid), and use `repo-api` for the repo facts. The write rows are not in `allowed-tools`, so the permission prompt guards them.

| Name | Command | Purpose |
| --- | --- | --- |
| `repo-api` | `gh api repos/<owner>/<repo> --jq '{private,default_branch,permissions,allow_squash_merge,allow_merge_commit,allow_rebase_merge,delete_branch_on_merge}'` | Repo facts; a failure means no access |
| `pr-view` | `gh api repos/<owner>/<repo>/pulls/<n>` | `number`, `html_url`, `title`, `body`, `user.login`, `base.ref`, `head.ref`, `head.sha`, `state`, `draft`, `head.repo.full_name`; linked issues come from the body's `Closes #n` lines |
| `reviews` | `gh api --paginate repos/<owner>/<repo>/pulls/<n>/reviews` | Reviews with `author_association` |
| `pr-comments` | `gh api --paginate repos/<owner>/<repo>/issues/<n>/comments` | PR conversation comments |
| `pr-checks` | `gh api repos/<owner>/<repo>/commits/<head sha>/check-runs` | Check runs; failing = `conclusion` `failure`; the job id is `id`, the link `html_url` |
| `check-log` | `gh api repos/<owner>/<repo>/actions/jobs/<job id>/logs` | Job log text; same data-handling rules as the base row |
| `issue-view` | `gh api repos/<owner>/<repo>/issues/<number> --jq '{title,body,state}'` | Linked issue text |
| `pr-files` | `gh api --paginate repos/<owner>/<repo>/pulls/<n>/files --jq '.[].filename'` | Changed files (the write-scope list) |
| `review-threads` | `gh api repos/<owner>/<repo>/pulls/<n>/ccr/review_threads` | Threads with `id`, `isResolved`, `isOutdated`, and comments |
| `thread-reply` | `gh api -X POST repos/<owner>/<repo>/pulls/<n>/comments/<comment id>/replies -F body=@<file>` | Write: reply to a thread by its first comment's id |
| `pr-comment` | `gh api -X POST repos/<owner>/<repo>/issues/<n>/comments -F body=@<file>` | Write: one PR comment listing each review-body item and its outcome |
| `sig-check` | `git log --format=%G? 'origin/<head>..HEAD'` | Cloud: unsigned (`N`) commits are expected; note them under `Open:` instead of stopping |
