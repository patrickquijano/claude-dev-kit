# CDK — Claude Dev Kit

Claude Code plugin providing a development kit — skills and custom agents — for any framework or language.

Adds guided Git and GitHub workflows (signed atomic commits, rebases, issues, pull requests, reviews, releases) plus skill, README, and CLAUDE.md authoring with scored rubrics, so Claude follows the same conventions in every repository.

> **Status:** pre-1.0 (v0.19.3). This repo changes a lot: skills and agents may be renamed or removed in any minor release, so pin a version. Breaking changes are listed in [CHANGELOG.md](CHANGELOG.md).

- [Compatibility](#compatibility)
- [Install](#install)
- [Components](#components)
- [Versioning and changelog](#versioning-and-changelog)
- [Development](#development)
- [Contributing](#contributing)
- [Support](#support)
- [License](#license)

## Compatibility

- [Claude Code](https://code.claude.com/docs) CLI (`claude`).
- Python 3.12 or newer, with `python3` on `PATH` (on Windows, the Microsoft Store Python provides `python3`). Every skill script runs on the Python standard library alone; a skill with a script checks `python3 --version` first and stops with the reason when Python is missing.
- Git; commit, rebase, and cherry-pick skills sign commits and stop when no signing key is set up (cloud sessions excepted, below). `/cdk:setup-git` SSH signing needs Git 2.34+; OpenPGP needs GnuPG.
- [`glab`](https://gitlab.com/gitlab-org/cli) CLI, authenticated, optional: `/cdk:commit-changes`, `/cdk:rebase-onto`, and `/cdk:delete-branches` use it to look up GitLab protected branches and merge requests, and `/cdk:update-changelog` to look up merge requests; the GitLab merge request skills and `/cdk:create-gitlab-issue` use it when the GitLab MCP server is not connected.
- [`gh`](https://cli.github.com/) CLI, authenticated, for the pull request skills, `/cdk:create-github-release`, and `/cdk:create-github-issue` when the GitHub MCP server is not connected, and for the protected branch and pull request lookups of `/cdk:commit-changes`, `/cdk:rebase-onto`, and `/cdk:delete-branches`, and the pull request lookups of `/cdk:update-changelog`; always for the labels and the assignee that `/cdk:open-github-pull-request` sets, and for the GitHub Projects skills (`/cdk:manage-github-project`, `/cdk:manage-github-project-items`, `/cdk:triage-github-project-items`, `/cdk:refine-github-project-backlog`, `/cdk:report-github-project`), whose token needs the `project` scope for writes (`gh auth refresh -s project`) or `read:project` for read-only runs.
- GitHub and GitLab MCP servers optional: skills call their tools first and fall back to `gh`/`glab` when a server is not connected or errors.
- [`uv`](https://docs.astral.sh/uv/) for `/cdk:setup-spec-kit` when `specify` is not installed; `uv` or `pipx` (Python 3.11.5 to 3.14) for `/cdk:setup-graphify` when `graphify` is not installed; `uv` (`uvx`) or `pipx` optional for `/cdk:update-dependabot` schema checks, without either it uses a manual checklist.
- Node.js with npm, pnpm, yarn, or bun for `/cdk:setup-husky`, `/cdk:setup-nextjs-app` (Node.js at least the version in Next.js `engines.node`), and the npm tools of `/cdk:setup-formatters` and `/cdk:setup-linters`; `/cdk:setup-husky` hooks still run commitlint through Node.js.
- The project's package manager for `/cdk:upgrade-dependencies`.
- The .NET SDK (`dotnet`) and `curl` for `/cdk:setup-dotnet-api`; PHP and Composer for `/cdk:setup-laravel-api`.
- Docker for `/cdk:build-dockerfile` build checks (`hadolint` optional), for `/cdk:setup-devcontainer` Compose checks ([`@devcontainers/cli`](https://github.com/devcontainers/cli) optional for `devcontainer read-configuration`), and for `/cdk:setup-local-sonarqube` (the generated `compose.sonar.yaml` runs the SonarQube server and scanner as containers; no host install). `/cdk:build-docker-compose` and `/cdk:build-docker-swarm-compose` use Docker for their `config` check and Node with `npx` for [`dclint`](https://github.com/zavoloklom/docker-compose-linter); `config` is skipped without Docker, and `dclint` when Node is too old for it.
- `/cdk:build-github-workflow` and `/cdk:build-github-action`: authenticated [`gh`](https://cli.github.com/) optional for action and release lookups; [`actionlint`](https://github.com/rhysd/actionlint) optional for validation; Docker optional for a Docker action's build check.
- `/cdk:build-gitlab-ci`: authenticated `glab` or a `GITLAB_TOKEN` optional for CI Lint validation; the token is sent only to the host in `GITLAB_HOST`, or to gitlab.com when `origin` is gitlab.com, so set `GITLAB_HOST` for a self-managed instance; falls back to `yamllint` or Python 3 with `yaml`.
- `/cdk:update-statusline`: set `NO_COLOR` to drop the colors from the status line script it installs. The script's auto-compact limit comes from `CLAUDE_CODE_AUTO_COMPACT_WINDOW`, ahead of the `autoCompactWindow` setting (either value is ignored under 100,000 tokens and capped at the context window); `DISABLE_AUTO_COMPACT=1` or `autoCompactEnabled: false` in settings drops the limit.
- `/cdk:setup-local-sonarqube`: set `SONAR_PORT` in the shell or `.env` to change the SonarQube host port in the generated `compose.sonar.yaml` (default `9000`). It caches Docker Hub tag lookups in `cdk/setup-local-sonarqube-tags.json` under `XDG_CACHE_HOME` (default `~/.cache`).
- Cloud sessions such as Claude Project threads (`CLAUDE_CODE_REMOTE=true`): the commit skills continue with unsigned commits (with `commit.gpgsign=true` they stop instead), `/cdk:switch-branch` does not push, the GitHub PR and issue skills use `gh api` REST rows, and skills that need tag pushes, release writes, GitHub Projects (GraphQL), or user-level settings (`/cdk:push-tags`, `/cdk:create-git-tag`, `/cdk:create-github-release`, the GitHub Projects skills, `/cdk:setup-git`, `/cdk:update-statusline`) stop with a reason, and so does `/cdk:cherry-pick-commits`, because a cloud session can push only its own branch. Local sessions are unchanged.
- Development only: Node.js >=22.13 with pnpm 12.26.0 (pinned by `packageManager` in `package.json`), Python 3.12+ with `pip install -r requirements-dev.txt` (`ruff`, `pytest`), `yamllint` and `yamlfmt` on `PATH`.
- `/cdk:build-workflow-skill` reads transcripts under `CLAUDE_CONFIG_DIR` (default `~/.claude`); only when that is set, `CLAUDE_CODE_PROJECT_DIR_NAME` can name the project's transcript folder.

## Install

```sh
claude plugin marketplace add https://github.com/patrickquijano/claude-dev-kit.git
claude plugin install cdk@claude-dev-kit
```

## Components

### Skills

A skill that reports findings (failed or skipped checks, gaps, open items) runs its own capped fix loop where it needs one and lists what is left under `Open:` before `Result:`. `/cdk:record-open-items` saves that list as a checklist outside the repository, in the project's `open/` folder in the Claude config directory (`~/.claude/projects/<project>/open/`, or under `CLAUDE_CONFIG_DIR`), so it outlives the session; `claude purge` deletes it; in a nested run only the outermost skill saves. Every skill takes `--yes` (unattended: no questions, recommended options taken, assumptions listed under `Open:`). Where no safe default exists, `--yes` does nothing: `/cdk:delete-branches` selects no branch, `/cdk:cherry-pick-commits` picks no commit, `/cdk:rebase-onto` aborts at the first conflict and skips the push, `/cdk:audit-code-security` takes `Report only` and fixes nothing, `/cdk:update-license` never picks a license (with no license file and no id it stops), and `/cdk:update-code-of-conduct` stops when it needs a reporting contact and has none. A skill may run another skill. Only `/cdk:switch-branch` switches or creates a branch and only `/cdk:commit-changes` commits; other skills run those two instead, except that `/cdk:rebase-onto` and `/cdk:cherry-pick-commits` replay existing commits.

The issue, pull request, merge request, merge, and review skills (not the release skill) add a hook that blocks a `gh` or `glab` post reading text from a file outside a new `mktemp -d` folder. It stays on until you leave the conversation, so it also covers your own later `gh` and `glab` posts through Claude: have Claude write the file in a new `mktemp -d` folder, then post it in a later response. It needs `python3` on `PATH`, and it still accepts a file left in an older `mktemp -d` folder.

| Skill | Purpose |
| --- | --- |
| `/cdk:assess-spec-kit-idea` | Assess an idea with Spec Kit intake to decide; on go, prints a feature brief to build from. Never overwrites an existing assessment. |
| `/cdk:build-hook` | Create or update a Claude Code hook at plugin, project, or user scope from a described need, using the live hooks reference. |
| `/cdk:build-format-lint-hooks` | Build two project hooks in the repo you run it in: `PostToolUse` formats and lints each edited file, and `Stop` formats and lints the whole repo. Both send lint errors back to Claude to fix. It wires in only the formatters and linters the repo already configures, and writes them through `/cdk:build-hook`. |
| `/cdk:build-subagent` | Interview (asks name, model, and effort with reasoned recommendations; color is derived from the tools), then create or update a subagent in personal, project, or plugin scope: write it through `/cdk:implement-spec`, check it with the bundled `check-agent` script (up to 3 fix rounds, each through `/cdk:implement-spec`), then run `/cdk:audit-subagent --report-only`, extending by 3 more rounds or stopping at the 3-round cap. |
| `/cdk:build-docker-compose` | Write, improve, or review a plain Docker Compose file (Compose / DevContainer): asks the app type (Backend API or Frontend UI), then the Dockerfile question and backing services for a backend; `compose.yaml` or `compose.<scope>.yaml`, exact-tag images from Docker Hub, researched practices, validated with `docker compose config` and linted with `dclint`; never starts containers, suggests `/cdk:build-dockerfile` when a Dockerfile is missing, and hands Swarm stacks to `/cdk:build-docker-swarm-compose`. |
| `/cdk:build-docker-swarm-compose` | Write, improve, or review a hardened Docker Swarm stack file for `docker stack deploy`: all capabilities dropped (an update adds no unasked hardening), exact image tags, hash-named secrets and configs; not for plain Compose (use `/cdk:build-docker-compose`); may suggest writing a Dockerfile. |
| `/cdk:build-dockerfile` | Write, improve, or review a multi-stage, tag-pinned Debian/Ubuntu/Alpine slim Dockerfile and `.dockerignore` from input and repo facts. |
| `/cdk:build-github-workflow` | Write or update GitHub Actions workflow files in `.github/workflows` (CI, release, deploy, scheduled, PR automation): actions pinned to a full commit SHA, least privilege, validated with the bundled `check-workflows` script. |
| `/cdk:build-github-action` | Create or update a custom GitHub Action (composite, JavaScript, or Docker) with `action.yml`, a test workflow, and a README, validated with the bundled `check-action` script. |
| `/cdk:build-gitlab-ci` | Create or update a GitLab CI/CD pipeline: a thin `.gitlab-ci.yml` plus one file per job in `.gitlab/ci`, exact image tags, validated with CI Lint. |
| `/cdk:update-rules` | Merge guidelines and engineering principles into CLAUDE.md and `.claude/rules`, each write through `/cdk:implement-spec`; score /100 until ≥95 (at the 3-round cap you extend by 3 more rounds or stop). |
| `/cdk:update-readme` | Create or update README.md from templates and link existing license, `CONTRIBUTING.md`, and `CODE_OF_CONDUCT.md` files, each write through `/cdk:implement-spec`, score it /100, iterate until ≥95 (at the 3-round cap you extend by 3 more rounds or stop). |
| `/cdk:build-skill` | Create, update, or improve a skill, self-contained and Claude Code-only: gather scope and target path, stop when the input is not a skill fit, build from a bundled template under one rules file, write through `/cdk:implement-spec`, run the bundled `validate-skill` script (up to 3 fix rounds), then audit it through `/cdk:audit-skill` and write routing evals; at the 3-round cap you extend by 3 more rounds or stop. Built task skills take `--yes`. |
| `/cdk:build-workflow-skill` | Find a workflow you repeat in the current and past sessions of a repo, then build it into a skill through `/cdk:build-skill`. It reads that project's local Claude Code transcripts with a bundled read-only script that redacts secret-shaped values. Needs Python 3.12+. Redaction is best-effort, not a guarantee. |
| `/cdk:audit-skill` | Audit one or more skills against a Pass / Fail / Not checked checklist, score each category 1–5 (informational), and fix the Fails you approve through `/cdk:implement-spec`, then re-audit once. `--report-only` reports the checklist without a score, question, or edit. |
| `/cdk:audit-subagent` | Audit one or more subagents against a Pass / Fail / Not checked checklist, score each category 1–5 (informational), and fix the Fails you approve through `/cdk:implement-spec`, then re-audit once. `--report-only` reports the checklist without a score, question, or edit. |
| `/cdk:audit-code` | Audit code across a git diff, recent changes, or the whole codebase for red flags, potential issues, performance, misconfiguration, and improvements: reviewers run in parallel by kind, then blocking findings are fixed through `/cdk:implement-spec` in up to 3 rounds, and a scoped file changed since review stops the fix. Takes `--yes`, a scope word (`diff`, `recent`, or `all`), paths, and focus text. Never commits or pushes; to review and commit local changes, use `/cdk:review-code-changes` instead. |
| `/cdk:audit-code-security` | Audit a whole repo for exploitable security flaws: map trust boundaries and sinks, hunt each unit in parallel waves by `--profile` (`quick`, `standard`, or `deep`), verify each candidate, then report confirmed findings and fix them through `/cdk:implement-spec` only when you answer `Fix now`; a finding in a CI or hook file is never fixed there and is listed under `Open:`. Scope with paths or `--range <a>..<b>` (`<b>` must resolve to `HEAD`); run files stay under `.cdk-security-audit/`. |
| `/cdk:commit-changes` | Small changes: one signed commit, no subagent; large ones: atomic groups via analyzer; on a protected branch it runs `/cdk:switch-branch` first. Prints the plan, then commits. Never pushes. |
| `/cdk:create-git-tag` | Create a signed annotated git tag at HEAD from the newest dated version in `CHANGELOG.md`; local only, never pushed. |
| `/cdk:push-commits` | Push the current branch's pending commits to origin, creating the remote branch and upstream if missing; stops with the reason when none are pending, on a protected branch, on a detached HEAD, or on an unsigned commit (a cloud session pushes it and lists it under `Open:`). No force. |
| `/cdk:commit-push-changes` | Commit every uncommitted change through `/cdk:commit-changes`, or only the files or folders you name, then push through `/cdk:push-commits`; a clean tree goes straight to the push, and a stopped commit step pushes nothing. |
| `/cdk:push-tags` | Push local git tags missing on the remote by explicit name, and report tags that differ between local and remote. No force. |
| `/cdk:address-github-pull-request-review` | Address unresolved review threads (outdated included), review-body items, and failing checks on a GitHub PR: triage by severity, fix every fixable item in one `/cdk:implement-spec` call (root cause and sibling occurrences, with tests, verified there), atomic signed commits through `/cdk:commit-changes`, one push, then reply on each thread (fixed with the short SHA, or invalid and needs-clarification items explained) plus one PR comment for review-body items; every item is tracked in a ledger. Never force-pushes or resolves threads; `--nits-only` fixes only `nit` and fix-bearing `question` items; `--dry-run` prints the push and replies. |
| `/cdk:address-gitlab-merge-request-review` | Address open discussions, review-body items, and failing pipelines on a GitLab MR: triage by severity, fix every fixable item in one `/cdk:implement-spec` call (root cause and sibling occurrences, with tests, verified there), atomic signed commits through `/cdk:commit-changes`, one push, then reply on each discussion (fixed with the short SHA, or invalid and needs-clarification items explained) plus one MR comment for review-body items; every item is tracked in a ledger. Never force-pushes or resolves discussions; `--nits-only` fixes only `nit` and fix-bearing `question` items; `--dry-run` prints the push and replies. |
| `/cdk:address-open-items` | Work through the `Open:` items a run reported, from pasted text, the last list, a report path, or the project's saved checklists; fixes the clear ones, asks the rest in one batch, ticks each saved item once its fix is verified (a checklist file is deleted when all its items are ticked), then commits through `/cdk:commit-changes` and pushes once through `/cdk:push-commits`. |
| `/cdk:record-open-items` | Save a run's `Open:` items to `~/.claude/projects/<project>/open/<yyyymmddhhmiss>.md` (or under `CLAUDE_CONFIG_DIR`) as an unticked checklist, never repeating an item saved there; a skill that leaves open items runs it just before printing its final report. All worktrees of a repository share the folder, except the linked worktrees of a submodule or a `--separate-git-dir` repository. Checklists that an older version saved in `.claude/open/` are moved there unless git tracks them. |
| `/cdk:create-github-release` | Create a GitHub release with notes from the `CHANGELOG.md` section, or update one by tag, URL, or ID: weighted tag and draft-or-publish questions; the tag must already exist, signed and pushed, or it stops. No force. |
| `/cdk:create-github-issue` | Create a GitHub issue from the repo's template, or update one by URL or number, filling every field from cited sources and setting only labels that exist; GitHub MCP first, `gh` fallback. Checks for open duplicates first. |
| `/cdk:create-gitlab-issue` | Create a GitLab issue from the project's template, or update one by URL or IID, filling every field from cited sources and setting only labels that exist; quick-action lines become labels or are stripped. GitLab MCP first, `glab` fallback. Checks for open duplicates first. |
| `/cdk:manage-github-project` | Create or update a GitHub Projects v2 board with the `gh` CLI: title, description, readme, visibility, custom fields, single-select options, views, and the linked repository. |
| `/cdk:manage-github-project-items` | Add and update board items with the `gh` CLI (draft items, linked issues or PRs, field values, archive), with a duplicate check, one confirmation of the list (again per batch over 20 items), and one for each archive. |
| `/cdk:triage-github-project-items` | Propose priority, assignee, status, and other fields for untriaged board items, then apply the confirmed changes in batches. |
| `/cdk:refine-github-project-backlog` | Turn a rough request or vague item into a Bug, Task, or Feature story with a title of at most 60 characters and checkable acceptance criteria; proposes splits for oversized items. |
| `/cdk:report-github-project` | Build read-only board reports (status counts, assignee, priority, stale, blocked, sprint progress) and draft a status update that is never posted. |
| `/cdk:delete-branches` | Delete local, remote, or both git branches chosen from paged lists; excludes the default, host-protected, current, and worktree branches. Prints the plan before deleting; a not fully merged branch is force-deleted only after a per-branch Force delete answer; `--yes` selects no branch and never forces. |
| `/cdk:implement-spec` | Implement a spec end to end: plan through a read-only planner subagent, clarify goals, compare approaches, review the plan, implement inline for at most 3 planned files (a `cdk:plan-implementer` subagent for more, one per group with no shared file), review the changed files, test through a verifier subagent (it runs the project's tests, type check, and build, never the format check or lint), fix findings and open items, and iterate up to 3 rounds. Works without git when the caller passes a target directory, and edits only inside a caller-passed write scope. |
| `/cdk:fix-spec-kit-bug` | Extract bug evidence, run Spec Kit assess, fix, test; retry fix until verified (max 3). |
| `/cdk:rebase-onto` | Fetch, pick a target branch, rebase with signed commits, resolve conflicts with you; pushes only with a pinned `--force-with-lease` when the upstream is `origin/<branch>`. |
| `/cdk:cherry-pick-commits` | List the commits a source branch has and the target lacks, let you pick some, replay them signed on a temporary branch cut from the target, resolve conflicts with you, and open the PR or MR with `--base <target>`. Leaves out merge commits and patches already on the target; stops on uncommitted changes. |
| `/cdk:review-code-changes` | Review uncommitted and branch changes against optional intent text and the branch's commit messages, rate each finding by severity, fix `critical`, `major`, and `minor` ones through `/cdk:implement-spec` right after the review and re-judge only the reported items (3 rounds, no extension; no re-review when no file changed), then fix `nit` and `question` ones once after approval and commit through `/cdk:commit-changes`; reports a change over 400 lines and the owners of its paths; never pushes, and never reviews or changes a PR or MR. |
| `/cdk:review-github-pull-request` | Review one GitHub PR alone: resolve your own addressed threads, run a file-coverage check and a completeness sweep, post severity-labeled threads, request changes while a `critical`, `major`, or `minor` thread is open, hold the approval while a `question` is unanswered, and approve when none is left (`nit` never blocks). One review pinned to the head SHA; it reports a diff over 400 lines and the owners of its paths. Stops before reviewing when you are the PR author. Reviews a merged PR only when it was merged as an emergency. It never edits, commits, or pushes; the author fixes the threads. |
| `/cdk:review-gitlab-merge-request` | Review one GitLab MR alone: resolve your own addressed threads, run a file-coverage check and a completeness sweep, post severity-labeled threads, keep changes requested while a `critical`, `major`, or `minor` thread is open (shown by the unresolved discussions and summary note, as GitLab has no request-changes call), hold the approval while a `question` is unanswered, and approve when none is left (`nit` never blocks). It reports a diff over 400 lines and the owners of its paths. Stops before reviewing when you are the MR author. Reviews a merged MR only when it was merged as an emergency. It never edits, commits, or pushes; the author fixes the discussions. |
| `/cdk:merge-github-pull-request` | Merge one GitHub PR via the GitHub MCP server (`gh` fallback): ask the method (and branch cleanup unless the repo deletes merged branches itself) first, merge with the chosen method, verify the merge commit. Stops on a closed, draft, or conflicting PR, on a moved head, and on a failed merge gate (checks, a non-author approval of the latest commit, owner approval, blocking threads) unless you call the merge an emergency or a project rule waives approval; an emergency merge gets a comment with the late-review due date. Admin bypass only when your input asks for it and you own the PR. |
| `/cdk:merge-gitlab-merge-request` | Merge one GitLab MR via the GitLab MCP server (`glab` fallback) with the chosen method and branch cleanup. Stops on a failed merge gate (pipeline, a non-author approval of the latest commit, owner approval, blocking threads) unless you call the merge an emergency or a project rule waives approval; an emergency merge gets a note with the late-review due date. A refused merge is reported with the host's exact error; never bypasses protection. |
| `/cdk:interrogate-requirements` | Question a rough requirement, task, or spec round by round (max 3 questions, 5 rounds) until every requirement is unambiguous, then output a spec with a decisions and assumptions log; every claim labeled Verified, User-stated, or Unverified. |
| `/cdk:open-github-pull-request` | Create a GitHub PR from the diff, or update one by URL or number, with a Conventional Commits title and the repo's filled template (one bundled template when the repo has none); GitHub MCP first, `gh` fallback; `--draft`. Opens against the default branch, or the one given with `--base <branch>`; never changes the base of an open PR. Pushes the branch first when it is unpushed. Adds the existing labels that clearly fit; never creates, removes, or replaces a label. Assigns you when nobody is assigned; never removes or replaces an assignee. |
| `/cdk:open-gitlab-merge-request` | Create a GitLab merge request from the diff, or update one by IID, URL, or branch, with a Conventional Commits title and the project's filled template (one bundled template when the project has none); GitLab MCP first, `glab` fallback. Opens against the default branch, or the one given with `--base <branch>`; never changes the target of an open MR. Adds the existing labels that clearly fit; never creates, removes, or replaces a label. Assigns you when nobody is assigned; never removes or replaces an assignee. |
| `/cdk:draft-prompt` | Draft a brief Claude Code prompt from rough input (one-liner, brain-dump, bug report); drafts only and never runs it. |
| `/cdk:run-spec-kit` | Split a feature brief, run Spec Kit from constitution to converge, address open items after. Never switches branches; reports a branch the Spec Kit git hook creates. |
| `/cdk:setup-local-sonarqube` | Write `compose.sonar.yaml` with a pinned SonarQube Community Build and, for a supported stack, a Sonar Scanner service, plus `.vscode/tasks.json` tasks; it then configures the server (admin password, project, analysis token) into a gitignored `.env.sonar`; an unsupported stack gets a server-only file and a researched approach (prints the plan naming every effect first and never overwrites a file the plan does not name). |
| `/cdk:setup-devcontainer` | Detect stack and services, ask services and Claude Code, write a pinned image, Dockerfile, or Compose devcontainer with `/workspaces` mount and host extensions. |
| `/cdk:setup-dotnet-api` | Set up a .NET Clean Architecture Web API with the latest stable SDK: EF Core, Scalar, ULID, Serilog, FluentValidation, tests, and JSON:API; an existing solution gets only what is missing, verified with `dotnet build -warnaserror` and `dotnet test`. Runs only when you explicitly ask. |
| `/cdk:update-editorconfig` | Detect file types; create or update .editorconfig with a 4-space base, no final newline for Git, Markdown, and text files, and only non-redundant per-type overrides. |
| `/cdk:setup-formatters` | Set up one formatter per repo file type at a verified version, with its recommended config and the ignore paths found in the repo, aligned with any linter already present; asks for the style choices and is safe to re-run. |
| `/cdk:setup-linters` | Set up linters per repo file type at verified versions, with recommended configs, the ignore paths found in the repo, and rules aligned with any formatter already present; asks for the strictness choices and is safe to re-run. |
| `/cdk:setup-git` | Init repo; validate and repair identity and signing config, ask when unsure, test a signature; ignore lines for signing artifacts only. |
| `/cdk:setup-graphify` | Install graphify, add Claude and git hooks, build the graph, name communities, share graph and report, add ignores and rules. |
| `/cdk:setup-husky` | Install Husky; add commit message (header ≤72) and signing checks, commit rules file; LF endings, ignores. |
| `/cdk:setup-laravel-api` | Set up a Laravel API at the latest stable versions: data stores, Scalar docs, Pint, Pest, Boost, IDE Helper, ULID migrations, and JSON:API; an existing Laravel app gets only what is missing, verified with Pint, Pest, and the API docs generator check. Runs only when you explicitly ask. |
| `/cdk:setup-nextjs-app` | Set up a Next.js app at the latest stable versions with Tailwind CSS, Vitest, Playwright, Orval, Zod, MSW, and Faker at 80% coverage; an existing `next` app skips the scaffold, verified with lint, typecheck, Vitest coverage, and Playwright. Runs only when you explicitly ask. |
| `/cdk:setup-spec-kit` | Install Spec Kit, init with Claude, add agent-context/assess/bug extensions, set ignores. |
| `/cdk:switch-branch` | Fetch origin and fast-forward the current branch, then derive a Conventional Branch name from the input (a full name or a description), or from unique commits and changes when none is given, switch to it, push (`--yes` skips the push). When the current branch cannot be fast-forwarded, it asks whether to stop (`--yes` stops). Naming an existing branch, such as `main`, switches to it and fast-forwards it when possible, with no new branch and no push. |
| `/cdk:update-changelog` | Create or update CHANGELOG.md per Keep a Changelog from branch commits and working-tree changes; `release` cuts a dated version. Idempotent. |
| `/cdk:update-code-of-conduct` | Create or update CODE_OF_CONDUCT.md from the bundled Contributor Covenant 3.0 with your reporting contact and link it from the README; asks before replacing another code of conduct, and never overwrites a file git cannot restore. |
| `/cdk:update-contributing` | Create or update CONTRIBUTING.md from what the repo shows (setup, commands, branch and commit rules, pull requests) and link it from the README; never invents a command, rule, or contact, and never overwrites a file git cannot restore. |
| `/cdk:update-dependabot` | Create or update `.github/dependabot.yaml` from the repo's package ecosystems and directories, merged in place and schema-checked. |
| `/cdk:update-gitignore` | Explore the repo for generated, local, and secret paths, report each with evidence, and append the ones you approve to .gitignore. Idempotent. Shows the exact lines first and asks before writing. |
| `/cdk:update-license` | Create or update the license as `LICENSE.md` from bundled texts (MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause, GPL-3.0, LGPL-3.0, AGPL-3.0, MPL-2.0, Unlicense), link it from the README, and report stale license references; never overwrites a file git cannot restore. |
| `/cdk:update-statusline` | Create or update the user-scoped Claude Code status line so the git branch name gets a distinct emphasized color; backs up first and never rewrites an existing `statusLine` command path. User-invoked only. |
| `/cdk:upgrade-dependencies` | Find outdated packages, check breaking changes, apply fixes, and validate each upgrade. |

### Agents

Spawned by skills; Claude may also delegate to an agent directly when a task matches its description.

| Agent | Purpose |
| --- | --- |
| `cdk:version-resolver` | Resolve latest stable versions for one kind (`dependencies`, `images`, `packages`) for `build-docker-compose`, `build-docker-swarm-compose`, `upgrade-dependencies`, `setup-formatters`, `setup-linters`, `setup-dotnet-api`, `setup-laravel-api`, and `setup-nextjs-app`. |
| `cdk:change-analyzer` | Read changes and unique commits; draft atomic commit groups (`group`) or a branch name (`branch-name`) for `commit-changes` and `switch-branch`. |
| `cdk:rubric-scorer` | Score one kind (`skill-checklist`, `subagent-checklist`, `readme`, `project-instructions`) for `audit-subagent`, `audit-skill`, `update-readme`, `update-rules`: checklist categories 1–5, or a 100-point rubric with exact fixes. |
| `cdk:code-reviewer` | Review one area of a diff by `kind` (`intent`, `correctness`, `security`, `quality`, `sweep`, `threads`) for `audit-code`, `review-code-changes`, `review-github-pull-request`, `review-gitlab-merge-request`; read-only. |
| `cdk:security-reviewer` | Map trust boundaries and sinks (`recon`), hunt one ledger unit (`hunt`), or verify one candidate finding (`verify`) for `audit-code-security`; read-only. |
| `cdk:conflict-analyzer` | Analyze one conflicted file and propose a resolution for `rebase-onto`. |
| `cdk:repo-analyzer` | Collect repo facts for one kind (`devcontainer`, `gitignore`, `readme`, `instructions`) for `setup-devcontainer`, `update-contributing`, `update-gitignore`, `update-readme`, and `update-rules`. |
| `cdk:practices-reviewer` | Check a Dockerfile (`dockerfile`) or Compose file (`compose`) against practices, plus available linters for a Dockerfile, for `build-dockerfile`, `build-docker-compose`, and `build-docker-swarm-compose`. |
| `cdk:format-lint-analyzer` | Detect file types, roles, candidates, and package manager (`detect`), or run checks (`check`) for `setup-formatters` and `setup-linters`; `/cdk:build-format-lint-hooks` calls it in `detect` mode. |
| `cdk:plan-implementer` | Apply a requirement's chosen approach to the planned files for `implement-spec`. |
| `cdk:implementation-planner` | Plan a multi-file change from repo evidence and docs (goals with checks, compared approaches, ordered steps, risks) for `implement-spec`; read-only. |
| `cdk:change-verifier` | Run the repo's documented checks in check mode (`checks`), judge the diff against goals (`goals`), for `implement-spec` and `upgrade-dependencies`. |
| `cdk:speckit-open-items-analyzer` | Find open Spec Kit items and propose fixes per round for `run-spec-kit`. |
| `cdk:topic-researcher` | Research a topic across 3–6 sources and return cited, reconciled findings for `setup-dotnet-api`, `setup-laravel-api`, `setup-local-sonarqube`, `setup-nextjs-app`, `update-dependabot`, and `upgrade-dependencies`; delegate to it directly. |
| `cdk:codebase-explorer` | Read-only lookups by `kind` (`locate`, `hypothesis`, `facts`, `leftovers`, `triage`) for `implement-spec` and `upgrade-dependencies`. |

### Example

In a Claude Code session inside your repository:

```text
/cdk:update-readme score
```

Claude scores the existing `README.md` against the 100-point rubric and prints a per-criterion table with deductions. Score mode never writes files.

## Versioning and changelog

User-facing changes need a new `Unreleased` entry in `CHANGELOG.md`. The version level comes from the branch commits: breaking = major, `feat` = minor, otherwise patch. While the major version is 0, a breaking change bumps minor and everything else bumps patch; standard SemVer applies from 1.0.0. A version bump needs your confirmation and happens only for a PR or MR: edit the version in `.claude-plugin/plugin.json`, then run `/cdk:update-changelog`.

### Release automation

GitHub Actions in [`.github/workflows`](.github/workflows) check pull requests and publish releases:

- [`lint.yml`](.github/workflows/lint.yml): lint, test, and audit on every pull request to `main`.
- [`tag-release.yml`](.github/workflows/tag-release.yml): runs on every push to `main`. It reads the version from `.claude-plugin/plugin.json`, checks that `CHANGELOG.md` has that section, and creates the annotated tag `vX.Y.Z`. It skips when the tag already exists, so merges that do not bump the version change nothing. Run it from the Actions tab with a commit `sha` to backfill a release.
- [`release.yml`](.github/workflows/release.yml): called by `tag-release.yml`, and also runs on a hand-pushed `vX.Y.Z` tag. It tests, audits, and publishes the GitHub release from the version's `CHANGELOG.md` section (a prerelease when the tag has a `-` suffix).

A release is a normal pull request that bumps the `plugin.json` version and cuts the `CHANGELOG.md` section; merging it publishes the release. Tags made by the workflow are annotated but unsigned, because the GitHub API cannot sign them.

Breaking changes (mark the commit with `!`): renaming or removing a skill, slash command, or agent; changing a skill's arguments or required inputs, or an agent's `## Return` format callers parse; a hook a skill installs or generates that newly blocks, or a change to what it blocks; raising the minimum tool versions in Compatibility.

## Development

```sh
pnpm install                       # also installs Husky git hooks via prepare
pip install -r requirements-dev.txt # ruff and pytest for the Python scripts
pnpm run format
pnpm run lint                      # ruff, markdownlint-cli2, yamllint, yamlfmt, prettier
pnpm test                          # pytest: script tests and Markdown policy tests
pnpm run audit
claude plugin validate --strict .
claude plugin eval .               # LLM-graded eval suite in evals/; manual only, not run by hooks
claude --plugin-dir .              # test local checkout
```

## Contributing

- Commits: signed, Conventional Commits subject only, ≤72 characters. Husky `commit-msg` runs commitlint; check a message with `pnpm exec commitlint --edit <file>`.
- Branches: `<type>/<short-description>`. Never bypass hooks with `--no-verify`.
- CI: pull requests to `main` run [`.github/workflows/lint.yml`](.github/workflows/lint.yml) (`pnpm run lint`, `pnpm test`, and `pnpm run audit`, with `ruff` 0.17.8, `pytest` 9.2.0, `yamllint` 1.38.0, and `yamlfmt` v0.21.0).
- Standards: the Python rules ([`python.md`](.claude/rules/python.md), [`tests.md`](.claude/rules/tests.md)) and the plugin rules ([`plugin.md`](.claude/rules/plugin.md)) are checked by `ruff`, `pytest`, and `claude plugin validate --strict .`.
- Open pull requests with the [default template](.github/pull_request_template.md).

## Support

Open an issue at <https://github.com/patrickquijano/claude-dev-kit/issues>. Report a vulnerability privately, not in an issue: see the [security policy](SECURITY.md).

## License

[MIT](LICENSE) © 2026 Patrick Quijano
