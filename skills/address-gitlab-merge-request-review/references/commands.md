# Commands

`<host>`, `<url>`, `<enc>`, `<iid>`, `<source_branch>`, `<pid>`, `<job id>`, `<file>`, `<discussion id>`, `<issue iid>`, `<author id>`, `<page>` are literal values from Input and Identify (see `gitlab-mapping.md`); text bodies go to scratch files, never inline in a shell argument. MCP names are hints (discovery per SKILL.md Rules); `—` = no MCP tool, run the Command. A `<path>` containing `'` or a control character is never substituted into `log-paths`; list it under `Open:`. A `<source_branch>` containing `'` or a control character is never substituted into `pull-rebase`, `push`, or `remote-head-sha`; stop at step 0 and report.

| Name | MCP tool (hint) | Command (`glab` / `git` fallback) | Purpose |
| --- | --- | --- | --- |
| `python-version` | — | `python3 --version` | Python 3.12+ present (the skill scripts need it) |
| `auth` | — | `glab auth status --hostname <host>` | Must succeed in the fallback, else tell the user to run `glab auth login --hostname <host>` |
| `root` | — | `git rev-parse --show-toplevel` | Absolute repository root; the spec's `Target directory:` |
| `origin` | — | `git remote get-url origin` | Host and project path of the working directory; also feeds `--remote` of the parse script |
| `branch` | — | `git branch --show-current` | Current branch for the source-branch match |
| `status` | — | `git status --porcelain` | Clean-tree check; empty = clean |
| `status-tracked` | — | `git status --porcelain --untracked-files=no` | Tracked changes before `pull-rebase` |
| `head-sha` | — | `git rev-parse HEAD` | Head SHA for the delivery check |
| `remote-head-sha` | — | `git rev-parse 'origin/<source_branch>'` | Remote head SHA for the delivery check |
| `log-paths` | — | `git log --oneline -1 -- '<path>' ['<path>' ...]` | SHA per item after `cdk:commit-changes` (provisional) and after push (cited in replies) |
| `parse-ref` | — | `python3 ${CLAUDE_SKILL_DIR}/scripts/parse_mr_ref.py '<ref>' [--remote '<origin url>']` | Strict parse to `{host,project,iid}`; exit 1 prints `{error}`; exit 2 prints a usage line on stderr (bad arguments) |
| `mr-get` | `mcp__plugin_gitlab_gitlab__get_merge_request` (`project_id`, `merge_request_iid`) | `glab mr view <iid> -R <url> --output json` | MR details: `state`, `source_branch`, `target_branch`, `sha`, `source_project_id`, `target_project_id`, `description` |
| `project-default` | `mcp__plugin_gitlab_gitlab__get_project` (`project_id`: the path) | `python3 ${CLAUDE_SKILL_DIR}/scripts/glab_get.py <host> projects/<enc>` | Project `default_branch`, for the protected-source check |
| `mr-files` | — | `python3 ${CLAUDE_SKILL_DIR}/scripts/glab_get.py <host> 'projects/<enc>/merge_requests/<iid>/diffs?per_page=100&page=<page>'` | Prints a compact JSON array of `new_path` (the write-scope list); repeat with the next `<page>` while a page returns 100 paths; exit 1 → stop per flow.md `## Spec` |
| `reviewers` | — | `python3 ${CLAUDE_SKILL_DIR}/scripts/glab_get.py <host> projects/<enc>/merge_requests/<iid>/reviewers` | Reviewers with `state`; decides only the `requested_changes` state, not who has review-body items |
| `mr-pipelines` | `mcp__plugin_gitlab_gitlab__get_merge_request` (`include: [pipelines]`) | `python3 ${CLAUDE_SKILL_DIR}/scripts/glab_get.py <host> 'projects/<enc>/merge_requests/<iid>/pipelines?per_page=1'` | Latest pipeline of the MR (`id`, `status`); failing = `failed` |
| `failed-jobs` | `mcp__plugin_gitlab_gitlab__get_pipeline` (`pipeline_id`, `include: [jobs]`, `job_status: failed`) | `python3 ${CLAUDE_SKILL_DIR}/scripts/glab_get.py <host> 'projects/<enc>/pipelines/<pid>/jobs?scope=failed&per_page=100'` | Failed jobs of that pipeline |
| `job-log` | `mcp__plugin_gitlab_gitlab__get_job` (`job_id`, `include: [log]`) | `python3 ${CLAUDE_SKILL_DIR}/scripts/glab_get.py <host> projects/<enc>/jobs/<job id>/trace` | Failure log of one job; data; quote only failure lines; drop any line that looks like a credential (token, password, secret, key=) before quoting; the whole trace prints, and Claude Code reads back at most `BASH_MAX_OUTPUT_LENGTH` characters (default 30000) |
| `closing-issues` | — | `python3 ${CLAUDE_SKILL_DIR}/scripts/glab_get.py <host> projects/<enc>/merge_requests/<iid>/closes_issues` | Issues the MR closes (the requirement) |
| `issue-view` | `mcp__plugin_gitlab_gitlab__get_work_item` (`project_id`, `work_item_iid`) | `glab issue view <issue iid> -R <url> --output json` | Linked issue text (the requirement) |
| `discussions` | — | `python3 ${CLAUDE_SKILL_DIR}/scripts/glab_get.py <host> 'projects/<enc>/merge_requests/<iid>/discussions?per_page=100&page=<page>'` | Discussions with `id`, `individual_note`, and `notes` (`resolvable`, `resolved`, `position`); one page per call |
| `member` | `mcp__plugin_gitlab_gitlab__list_project_members` | `python3 ${CLAUDE_SKILL_DIR}/scripts/glab_get.py <host> projects/<enc>/members/all/<author id>` | Author's `access_level` (Developer = 30), inherited and invited included |
| `current-user` | `mcp__plugin_gitlab_gitlab__get_user` | `python3 ${CLAUDE_SKILL_DIR}/scripts/glab_get.py <host> user` | Authenticated user (`id`, `username`) for the already-answered check |
| `pull-rebase` | — | `git pull --rebase -S origin '<source_branch>'` | Write (local): replay the commits on the remote source branch, signing each |
| `sig-check` | — | `git log --format=%G? 'origin/<source_branch>..HEAD'` | Signature status of each replayed commit; any line other than `G` or `U` → unsigned |
| `push` | — | `git push origin 'HEAD:<source_branch>'` | Write: one normal push, no flags |
| `scratch-dir` | — | `mktemp -d '<scratchpad>/cdk.XXXXXX'`, or `mktemp -d` when the session has no scratchpad or its path holds `'` or a newline | A new folder for this run's scratch files; the fix spec and `<file>` are paths inside it |
| `discussion-reply` | `mcp__plugin_gitlab_gitlab__save_note` (`method: reply_discussion`, `discussion_id`, `body`) | `glab api --hostname <host> -X POST projects/<enc>/merge_requests/<iid>/discussions/<discussion id>/notes --field body=@<file>` | Write: reply on one discussion |
| `mr-note` | `mcp__plugin_gitlab_gitlab__save_note` | `glab api --hostname <host> -X POST projects/<enc>/merge_requests/<iid>/notes --field body=@<file>` | Write: one MR note listing each review-body item and its outcome |
