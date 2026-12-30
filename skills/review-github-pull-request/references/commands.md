# Commands

`<owner>`, `<repo>`, `<n>`, `<sha>`, `<path>`, `<file>` are literal values from Pre-flight and Resolve; text bodies go to scratch files, never inline in a shell argument; `<path>` is validated and single-quoted per the Rules in `SKILL.md`; `<last sha>` must match `^[0-9a-f]{40}$` and is single-quoted, any other value is rejected. The `gh_get.py` rows take exactly one endpoint (or the fixed `graphql <query-name> <owner> <repo> <n>` form), each shape adds its own fixed flags (`user`: none; `issue-comments`: `--paginate`; `file-at-sha`: `-H 'Accept: application/vnd.github.raw'`; `compare-diff`: `-H 'Accept: application/vnd.github.diff'`; `review-threads`: the fixed `graphql` arguments), and exit 2 for any other argument; the write rows are not granted and prompt.

| Name | Command | Purpose | MCP tool |
| --- | --- | --- | --- |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) | — |
| `auth-status` | `gh auth status` | Authenticated `gh` session | — |
| `origin` | `git remote get-url origin` | Host check, must be `github.com` (preloaded in Context) | — |
| `branch` | `git branch --show-current` | Current branch for the branch match (preloaded in Context) | — |
| `repo-view` | `gh repo view --json nameWithOwner,url` | Owner and repo of the working directory | — |
| `self` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py user` | Login of the reviewer: read `.login` from the JSON | `mcp__plugin_github_github__get_me` |
| `pr-resolve-url` | `gh pr view <url> --json number,url,state,isDraft,headRefOid` | Resolve a PR URL or number to its repo, state, and head | `mcp__plugin_github_github__pull_request_read` |
| `pr-for-branch` | `gh pr view '<branch>' --repo <owner>/<repo> --json number,url,state,isDraft,headRefOid,headRepositoryOwner` | Open PR whose head is the current branch; error = no match | `mcp__plugin_github_github__pull_request_read` |
| `pr-view` | `gh pr view <n> --repo <owner>/<repo> --json number,url,title,body,author,baseRefName,baseRefOid,headRefName,headRefOid,state,isDraft,isCrossRepository,closingIssuesReferences,files,commits,reviews,statusCheckRollup` | Full PR details, head SHA, and checks | `mcp__plugin_github_github__pull_request_read` |
| `pr-diff` | `gh pr diff <n> --repo <owner>/<repo>` | Unified diff to scratch | `mcp__plugin_github_github__pull_request_read` (`get_diff`) |
| `compare-diff` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py 'repos/<owner>/<repo>/compare/<last sha>...<sha>'` | Unified diff of the changes since the last reviewed SHA (re-review) to scratch; a 404 or unknown commit (e.g. after a force-push) → use `pr-diff` instead | — |
| `file-at-sha` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py 'repos/<owner>/<repo>/contents/<path>?ref=<sha>'` | One file at the head SHA (the owner list: at the base SHA) to scratch | `mcp__plugin_github_github__get_file_contents` |
| `issue-view` | `gh issue view <number> --repo <owner>/<repo> --json title,body,state` | Linked issue text | `mcp__plugin_github_github__issue_read` |
| `review-threads` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py graphql review-threads <owner> <repo> <n>` | Read query: open and resolved threads with their comments | — |
| `issue-comments` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py 'repos/<owner>/<repo>/issues/<n>/comments'` | Read: PR conversation comments (own summary lookup: author, marker, id, `Last reviewed SHA:`) | `mcp__plugin_github_github__pull_request_read` (`get_comments`) |
| `head-sha` | `gh pr view <n> --repo <owner>/<repo> --json headRefOid,state,isDraft` | Re-fetch the head SHA and state before posting | `mcp__plugin_github_github__pull_request_read` |
| `thread-resolve` | `gh api graphql -f query='mutation($t:ID!){resolveReviewThread(input:{threadId:$t}){thread{isResolved}}}' -f t=<thread id>` | Write: resolve one thread | — |
| `scratch-dir` | `mktemp -d '<scratchpad>/cdk.XXXXXX'`, or `mktemp -d` when the session has no scratchpad or its path holds `'` or a newline | A new folder for this run's scratch files; `<file>` is a path inside it | — |
| `summary-post` | `gh api repos/<owner>/<repo>/issues/<n>/comments -X POST -F body=@<file>` | Write: the one summary conversation comment (first review); the body carries the marker | `mcp__plugin_github_github__add_issue_comment` |
| `summary-update` | `gh api repos/<owner>/<repo>/issues/comments/<comment id> -X PATCH -F body=@<file>` | Write: edit the own summary in place (re-review); never a new comment | `mcp__plugin_github_github__update_issue_comment` |
| `review-create` | `gh api repos/<owner>/<repo>/pulls/<n>/reviews -X POST --input <file>` | Write: pending state review; the file holds `commit_id` and `body` = the marker only, no `event` (inline comments go through `add-comment`) | `mcp__plugin_github_github__pull_request_review_write` (`create`) |
| `add-comment` | `gh api graphql -f query='mutation($r:ID!,$p:String!,$l:Int!,$b:String!){addPullRequestReviewThread(input:{pullRequestReviewId:$r,path:$p,line:$l,side:RIGHT,body:$b}){thread{id}}}' -f r=<review node id> -f p='<path>' -F l=<line> -F b=@<file>` | Write: one inline thread (body ends with the marker) on the pending review | `mcp__plugin_github_github__add_comment_to_pending_review` |
| `review-submit` | `gh api repos/<owner>/<repo>/pulls/<n>/reviews/<review id>/events -X POST -f event=<EVENT> -F body=@<file>` | Write: submit the pending review as `REQUEST_CHANGES`, `COMMENT`, or `APPROVE`; the body file holds only the marker | `mcp__plugin_github_github__pull_request_review_write` (`submit_pending`) |

## Cloud rows

In a cloud session (`printenv CLAUDE_CODE_REMOTE` prints `true`) the GitHub MCP tools are absent and `gh pr`, `gh issue`, `gh repo view`, and GraphQL fail with HTTP 403. Run the row below in place of the row of the same name, skip `auth-status` (`gh auth status` can report a working token as invalid), and use `repo-api` for the repo facts. The write rows are not in `allowed-tools`, so the permission prompt guards them.

| Name | Command | Purpose |
| --- | --- | --- |
| `repo-api` | `gh api repos/<owner>/<repo> --jq '{private,default_branch,permissions,allow_squash_merge,allow_merge_commit,allow_rebase_merge,delete_branch_on_merge}'` | Repo facts; a failure means no access |
| `pr-resolve-url` / `pr-for-branch` / `pr-view` / `head-sha` | `gh api repos/<owner>/<repo>/pulls/<n>` (branch lookup: `gh api -X GET repos/<owner>/<repo>/pulls -f head='<owner>:<branch>' -f state=open`) | `number`, `html_url`, `state`, `draft`, `head.sha`, `head.repo.owner.login`, `title`, `body`, `user.login`, `base.ref`, `base.sha`; use the body's `Closes #n` lines for linked issues |
| `pr-view` files, commits, reviews | `gh api --paginate repos/<owner>/<repo>/pulls/<n>/files`, `…/commits`, `…/reviews`; checks: `gh api repos/<owner>/<repo>/commits/<head sha>/check-runs` | The rest of the PR details |
| `pr-diff` | `gh api -H 'Accept: application/vnd.github.diff' repos/<owner>/<repo>/pulls/<n>` | Unified diff to scratch |
| `issue-view` | `gh api repos/<owner>/<repo>/issues/<number> --jq '{title,body,state}'` | Linked issue text |
| `review-threads` | `gh api repos/<owner>/<repo>/pulls/<n>/ccr/review_threads` | Open and resolved threads with their comments |
| `thread-resolve` | `gh api -X POST repos/<owner>/<repo>/pulls/<n>/ccr/comments/<comment id>/resolve` | Write: resolve one thread by its first comment id |
| `add-comment` | `—` | No GraphQL: put every inline thread in the `comments` array (`path`, `line`, `side` `RIGHT`, `body` ending with the marker) of the `review-create` input file, so one call creates the pending review with its threads |
