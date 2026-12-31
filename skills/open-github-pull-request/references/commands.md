# Commands

`<owner>`, `<repo>`, `<n>`, `<head>`, `<default>`, `<base>`, `<path>`, `<title>`, `<label>`, `<login>`, `<file>`, `<title file>` are literal values from Input and earlier steps. Titles and bodies never go inline in a shell argument; the body goes to a scratch file (`--body-file`), the title is written to a scratch file and checked from stdin, and only a checked title (no quotes, metacharacters, or control chars) goes in `--title '<title>'`. MCP names are hints: discover the real ones at runtime with ToolSearch (`github pull request`); `—` = no MCP tool, run the Command.

| Name | MCP tool (hint) | Command (`gh` fallback) | Purpose |
| --- | --- | --- | --- |
| `python-version` | — | `python3 --version` | Python 3.12+ present (the skill scripts need it) |
| `auth` | — | `gh auth status` | Must succeed in the fallback, else tell the user to run `gh auth login` |
| `origin` | — | `git remote get-url origin` | Owner and repo of the working directory |
| `default-branch` | — | `git symbolic-ref --short refs/remotes/origin/HEAD` | `<default>`: output minus `origin/`; failure → ask |
| `base-fetch` | — | `git fetch origin '+refs/heads/<base>:refs/remotes/origin/<base>'` | Create with `--base` only, once (step 2): the base exists on `origin` and its ref is fresh |
| `head-branch` | — | `git branch --show-current` | Head of the new PR; empty (detached) → stop |
| `status` | — | `git status --porcelain=v1 --branch` | Uncommitted changes, upstream, ahead count |
| `pr-for-branch` | `mcp__plugin_github_github__list_pull_requests` (`head`, open) | `gh pr list --repo <owner>/<repo> --head '<head>' --state open --json number,url,title,body,isDraft,labels,assignees` | An open PR for the head branch → switch to update |
| `pr-get` | `mcp__plugin_github_github__pull_request_read` (`get`) | `gh pr view <n> --repo <owner>/<repo> --json number,url,title,body,state,isDraft,baseRefName,headRefName,labels,assignees` | Current title, body, state; not open → stop |
| `pr-diff` | `mcp__plugin_github_github__pull_request_read` (`get_diff`) | `gh pr diff <n> --repo <owner>/<repo>` | Diff of an existing PR |
| `pr-files` | `mcp__plugin_github_github__pull_request_read` (`get_files`) | `gh pr view <n> --repo <owner>/<repo> --json files` | Changed files of an existing PR |
| `commits` | — | `git log --format=%s%n%b --no-merges origin/<base>..HEAD` | Commit messages of the new PR, or of an update with unpushed commits |
| `diff` | — | `git diff origin/<base>...HEAD` | Diff of the new PR, or of an update with unpushed commits |
| `template-lookup` | `mcp__plugin_github_github__get_file_contents` (default branch) | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py 'repos/<owner>/<repo>/contents/<path>?ref=<default>'` | Probe the template paths in `body.md`; write a directory path with no trailing slash (`gh_get.py` rejects one); a directory listing lists candidates |
| `scratch-dir` | — | `mktemp -d '<scratchpad>/cdk.XXXXXX'`, or `mktemp -d` when the session has no scratchpad or its path holds `'` or a newline | A new folder for this run's scratch files; `<file>` and `<title file>` are paths inside it |
| `create` | `mcp__plugin_github_github__create_pull_request` (`base`: `<base>`) | `gh pr create --repo <owner>/<repo> --base '<base>' --head '<head>' --title '<title>' --body-file <file> [--draft]` | Write: open the PR |
| `update` | `mcp__plugin_github_github__update_pull_request` | `gh pr edit <n> --repo <owner>/<repo> --title '<title>' --body-file <file>` | Write: replace title and body |
| `label-list` | — | `gh label list --repo <owner>/<repo> --limit 10000 --json name,description` | The repo's existing labels |
| `label-add` | — | `gh pr edit <n> --repo <owner>/<repo> --add-label '<label>' [--add-label '<label>']...` | Write: add labels; keeps the ones set |
| `current-user` | — | `gh api user --jq .login` | The current user's login; use it only when it matches `^[A-Za-z0-9][A-Za-z0-9_-]*(\[bot\])?$` |
| `assignee-add` | — | `gh pr edit <n> --repo <owner>/<repo> --add-assignee '@me'` | Write: assign the current user; keeps the ones set |
| `push` | — | `git push -u origin '<head>:<head>'` | Write: one normal push, no flags |
| `check-title` | — | `python3 ${CLAUDE_SKILL_DIR}/scripts/check_title.py < <file>` | `{"ok":true}` exit 0, or `{"ok":false,"errors":[…]}` exit 1 |
| `strip-attribution` | — | `python3 ${CLAUDE_SKILL_DIR}/scripts/strip_attribution.py --title-file <title file> --body-file <file>` | Lists attribution in both files and removes it from `<file>`: `{"ok":true,…}` exit 0, or `{"ok":false,"title":[…],"body":[…],"hidden":[…]}` exit 1; exit 2 = bad arguments. `hidden` = kept `claude-projects-attribution` comments |
| `read-back` | `mcp__plugin_github_github__pull_request_read` (`get`), then `strip-attribution` on the two new files (step 8) | `gh pr view <n> --repo <owner>/<repo> --json title,body \| python3 ${CLAUDE_SKILL_DIR}/scripts/strip_attribution.py --host` | Reads the posted title and body and only reports: same output as `strip-attribution`; exit 2 = unreadable answer |

## Cloud rows

In a cloud session (`printenv CLAUDE_CODE_REMOTE` prints `true`) the GitHub MCP tools are absent and `gh pr`, `gh issue`, `gh repo view`, `gh label`, and GraphQL fail with HTTP 403. Run the row below in place of the row of the same name, skip `auth` (`gh auth status` can report a working token as invalid), and use `repo-api` for the repo facts. The write rows are not in `allowed-tools`, so the permission prompt guards them.

| Name | Command | Purpose |
| --- | --- | --- |
| `repo-api` | `gh api repos/<owner>/<repo> --jq '{private,default_branch,permissions,allow_squash_merge,allow_merge_commit,allow_rebase_merge,delete_branch_on_merge}'` | Repo facts; a failure means no access |
| `pr-for-branch` | `gh api -X GET repos/<owner>/<repo>/pulls -f head='<owner>:<head>' -f state=open` | Open PRs for the head; empty array = none |
| `pr-get` | `gh api repos/<owner>/<repo>/pulls/<n>` | `number`, `html_url`, `title`, `body`, `state`, `draft`, `base.ref`, `head.ref`, `labels`, `assignees` |
| `pr-diff` | `gh api -H 'Accept: application/vnd.github.diff' repos/<owner>/<repo>/pulls/<n>` | Diff of an existing PR |
| `pr-files` | `gh api --paginate repos/<owner>/<repo>/pulls/<n>/files --jq '.[].filename'` | Changed files of an existing PR |
| `create` | `gh api -X POST repos/<owner>/<repo>/pulls -F title=@<title file> -F body=@<file> -f head='<head>' -f base='<base>' [-F draft=true]` | Write: open the PR; title and body come from files, never inline |
| `update` | `gh api -X PATCH repos/<owner>/<repo>/pulls/<n> -F title=@<title file> -F body=@<file>` | Write: replace title and body |
| `label-list` | `gh api --paginate 'repos/<owner>/<repo>/labels?per_page=100'` | The repo's existing labels |
| `label-add` | `gh api -X POST repos/<owner>/<repo>/issues/<n>/labels -f 'labels[]=<label>' [-f 'labels[]=<label>']...` | Write: add labels; keeps the ones set |
| `current-user` | `gh api user --jq .login` | The current user's login; use it only when it matches `^[A-Za-z0-9][A-Za-z0-9_-]*(\[bot\])?$` |
| `assignee-add` | `gh api -X POST repos/<owner>/<repo>/issues/<n>/assignees -f 'assignees[]=<login>'` | Write: assign that login; keeps the ones set |
| `read-back` | `gh api repos/<owner>/<repo>/pulls/<n> \| python3 ${CLAUDE_SKILL_DIR}/scripts/strip_attribution.py --host` | Reads the posted title and body and only reports |
