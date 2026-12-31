# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.19.0] - 2026-12-31

### Changed

- Breaking: the issue, pull request, merge request, merge, and review skills block a `gh` or `glab` post that reads text from a file outside a new `mktemp -d` folder.
- After one of those skills runs, the block also applies to your own later `gh` and `glab` posts through Claude, until you leave the conversation.
- To post a blocked file, have Claude write it in a new `mktemp -d` folder, then post it in a later response.
- The block needs a working `python3`, and it still accepts a file left in an older `mktemp -d` folder.
- `/cdk:manage-github-project-items` treats a change to a linked issue's body or title as an update, and new body text replaces the part you name.

### Fixed

- `/cdk:manage-github-project-items` writes issue body files in a new folder and posts them in a later response, so the new block accepts them.

## [0.18.6] - 2026-12-30

### Fixed

- `/cdk:address-open-items` and `/cdk:record-open-items` keep the old checklist when a write fails, for example on a full disk.
- The issue, pull request, merge request, merge, and review skills tell Claude to write scratch files in a new folder on each run, and to post only after writing. This makes it less likely that text from an earlier run is posted, but a smaller model can still do it.

## [0.18.5] - 2026-12-30

### Changed

- `/cdk:record-open-items` saves checklists outside the repository, in the project's `open/` folder in the Claude config directory (`~/.claude/projects/<project>/open/`, or under `CLAUDE_CONFIG_DIR`), and `/cdk:address-open-items` reads them there. All worktrees of a repository share the folder, except the linked worktrees of a submodule or a `--separate-git-dir` repository. `claude purge` deletes it with the project's transcripts.
- Both skills move checklists that an older version saved in `.claude/open/` to the new folder on their next run. A checklist that git tracks stays where it is, and the report names it.

### Fixed

- `/cdk:record-open-items` no longer saves the items of an earlier run when an old items file exists in the scratch folder.
- `/cdk:record-open-items` and `/cdk:address-open-items` report a blocked folder with its path instead of a raw error.

## [0.18.4] - 2026-12-30

### Fixed

- `/cdk:setup-linters` and `/cdk:setup-formatters` print their plan through a script before they install or write, because text between tool calls may not be shown. The plan names the versions, files, file types, settings, ignore paths, and sources.
- `/cdk:setup-linters` and `/cdk:setup-formatters` also plan a tool for each file type that only their own new files add, such as a `.hadolint.yaml` in a repository with no other YAML file.

## [0.18.3] - 2026-12-30

### Added

- `/cdk:setup-linters` and `/cdk:setup-formatters` name the documentation page behind each new config, and say whether they read it, on a `Config sources:` report line.
- `/cdk:setup-linters` and `/cdk:setup-formatters` report nested repositories and submodules, and directories whose files are only partly ignored by git, for you to review.

### Changed

- `/cdk:setup-linters` and `/cdk:setup-formatters` recommend the style or strictness option that scores highest for your repository; their own default wins only a tie, and `--yes` still takes it.

### Fixed

- `/cdk:setup-linters` and `/cdk:setup-formatters` no longer treat a file as generated because its text only mentions generated code, and no longer let your private git excludes change the ignore paths they write.
- `/cdk:setup-linters` and `/cdk:setup-formatters` write working ignore entries for paths with special characters in Ruff and Flake8, and for directories at any depth in SwiftLint and SwiftFormat.
- `/cdk:setup-linters` and `/cdk:setup-formatters` end with their full report also after they save open items, and name the failed step and its first error line.

## [0.18.2] - 2026-12-29

### Added

- `/cdk:setup-linters` and `/cdk:setup-formatters` list every file git does not ignore, tracked or not, and report how many files need no tool.
- `/cdk:setup-linters` and `/cdk:setup-formatters` cover more file types, for example JSON5, Astro, MDX, GraphQL, Protobuf, more XML files, and Git hooks with no file extension.
- `/cdk:setup-linters` and `/cdk:setup-formatters` ask for the main style and strictness choices of a new tool, with a scored recommendation.
- `/cdk:setup-formatters` reads the existing linter configs, writes matching formatter settings, and lists what it cannot match.

### Changed

- `/cdk:setup-linters` and `/cdk:setup-formatters` are idempotent: a second run on an unchanged repository writes nothing and asks nothing, whichever skill ran first.
- `/cdk:setup-linters` and `/cdk:setup-formatters` write only settings that change a result, and no config file when the tool defaults are enough and there is no path to ignore.
- `/cdk:setup-linters` and `/cdk:setup-formatters` find the paths to ignore in the repository itself, for example build output, installed packages, lock files, and generated files, and write each one to the ignore setting of every tool that reads it.
- `/cdk:setup-linters` and `/cdk:setup-formatters` look up the recommended configuration of each tool in its official documentation before they write it.
- `/cdk:setup-formatters` recommends the `@PER-CS` rule set for PHP-CS-Fixer, and `/cdk:setup-linters` turns off the PHP_CodeSniffer rules that reject its output.
- `/cdk:setup-formatters` recommends single quotes and no trailing commas for Prettier, and no longer sets its print width or prose wrap.
- `/cdk:setup-linters` takes line length, quotes, and spacing from the formatter already present.

### Fixed

- `/cdk:setup-linters` lints `.jsx` and `.markdown` files, and TypeScript inside Vue and Svelte files.
- `/cdk:setup-linters` quotes and checks repository file names before it passes them to a linter.

## [0.18.1] - 2026-12-29

### Added

- `/cdk:review-code-changes`, `/cdk:review-github-pull-request`, and `/cdk:review-gitlab-merge-request` report when a change is over 400 lines and who owns its paths.
- `/cdk:merge-github-pull-request` and `/cdk:merge-gitlab-merge-request` merge past a failed gate when you call it an emergency, then comment the reason and late-review due date.
- `/cdk:review-github-pull-request` and `/cdk:review-gitlab-merge-request` review a merged PR or MR that was marked for a late review.
- A project rule can waive the approval and owner gates of the merge skills, for example for a solo maintainer.

### Changed

- `/cdk:merge-github-pull-request` and `/cdk:merge-gitlab-merge-request` stop on failing checks, a missing approval of the latest commit, a missing owner approval, or a blocking thread.
- `/cdk:open-github-pull-request` and `/cdk:open-gitlab-merge-request` use one bundled description template instead of five; a repository's own template still comes first.
- An unanswered review question now holds a PR or MR approval; it never requests changes.
- Review threads start with `issue (blocking, <severity>):`, `question:`, or `nitpick (non-blocking):` instead of `[<severity>]`; older threads are still recognized.
- `/cdk:review-github-pull-request` and `/cdk:review-gitlab-merge-request` stop before reviewing when you are the author of the PR or MR.
- `/cdk:review-code-changes` stops when asked to review or change a PR or MR, and names the skill to use instead.
- `/cdk:review-github-pull-request` and `/cdk:review-gitlab-merge-request` resolve their own nit threads after an approval, so those threads do not block the merge.
- `cdk:code-reviewer` checks requirements and design first, and also checks resource leaks, migrations, rollback, and logs.
- `cdk:change-verifier` and `cdk:conflict-analyzer` run at `high` effort instead of `medium`, still on Sonnet.

### Removed

- `/cdk:review-github-pull-request` and `/cdk:review-gitlab-merge-request` no longer fix, commit, or push; run the matching address skill to fix review threads.

### Fixed

- `/cdk:build-subagent` no longer rejects a valid subagent file when a comment follows a quoted value or a list item.

## [0.18.0] - 2026-12-29

### Changed

- `/cdk:build-subagent` picks a subagent's `model` and `effort` as one pair from a criteria table.
- `/cdk:build-subagent` asks you to choose the recommended pair, one step up, one step down, or inheriting the session defaults.
- `/cdk:audit-subagent` judges `model` and `effort` against the same table and passes a pair that fits.
- `/cdk:audit-subagent` asks with the same four options before it changes a pair that does not fit.
- `/cdk:audit-subagent` accepts `model: inherit` without an `effort`, and fails `model: inherit` with one.
- `/cdk:build-subagent` rejects a Haiku model with `xhigh` or `max` effort, and no longer warns when both fields are left out.
- `cdk:security-reviewer` runs on Opus instead of Sonnet, still at `high` effort.

### Fixed

- `/cdk:build-subagent` asks which subagent you mean when an update or improve request names one that does not exist, instead of creating it.
- `/cdk:build-subagent` states the correct order in which Claude Code reads `CLAUDE_CODE_SUBAGENT_MODEL` and a subagent's `model`.

## [0.17.4] - 2026-12-29

### Added

- `/cdk:record-open-items` saves a run's `Open:` items as an unticked checklist under `.claude/open/`, skipping items already saved there.

### Changed

- Skills that end with `Open:` items now write them to a checklist file under `.claude/open/` as their last step.
- The `.claude/open/` folder ignores itself in git, so saved checklists are not committed.
- In a nested run only the outermost skill saves, and it lists the `Open:` items of the skills it calls.
- `--dry-run` runs save no open items.
- `/cdk:address-open-items` also works through saved, unticked items when you pass no items or report path.
- `/cdk:address-open-items` ticks saved items it fixes or finds already resolved, and deletes a checklist once all are ticked.
- `/cdk:address-open-items` skips saved checklists that git tracks and lists their paths under `Open:`.
- `/cdk:address-open-items` now needs Python 3.12 or newer.

## [0.17.3] - 2026-12-29

### Added

- `/cdk:build-dockerfile` writes, updates, or reviews a Dockerfile you name, such as `Dockerfile.dev`, not only the app's `Dockerfile`.

### Changed

- `/cdk:audit-code-security` no longer fixes findings in CI or hook files; it lists them under `Open:` for you to apply.
- The GitHub and GitLab review skills also send their older open, undisputed blocking threads to the fix step.
- `/cdk:build-docker-swarm-compose` hardens services it adds to an existing stack as it does new ones; existing services stay unchanged.
- `/cdk:build-docker-compose` reads other files your request names to collect service details, but never `.env*` or secret files.
- `/cdk:build-github-workflow` and `/cdk:build-gitlab-ci` updates list findings on untouched lines under `Open:` instead of fixing them.
- `/cdk:build-gitlab-ci` keeps images on the project's declared version line and lists newer picks under `Open:`.
- `/cdk:build-github-action` ends with `Result: stopped` when installing dependencies fails.
- Audit fix rounds in `/cdk:build-skill` and `/cdk:build-subagent` stay in the target and keep its name, job, and scope.
- `/cdk:build-subagent` no longer asks for a scope when your path names the file, and stops under `--yes` on an ambiguous target.
- `/cdk:triage-github-project-items` proposes values only for empty fields and never changes existing ones, including assignees.
- `/cdk:triage-github-project-items` asks when the top option scores 40 to 59, or 40 or more with a close second.
- `/cdk:triage-github-project-items` assigns a draft item only to a login you name.
- The duplicate search of `/cdk:manage-github-project-items` includes closed items on the board.

### Fixed

- Builder skills that write through `/cdk:implement-spec` continue to validation and their report after it returns.
- Skills that shorten a long `/cdk:implement-spec` report keep its `Result:` and `Stopped:` lines.
- `/cdk:build-docker-compose` and `/cdk:build-docker-swarm-compose` keep the file path you name, and review mode stops when it is missing.
- `/cdk:build-github-action` updates a standalone action's README and CHANGELOG only after the last fix round.
- `/cdk:audit-code-security` no longer loses files from large repositories when its recon report is long.
- `/cdk:audit-code-security` ends as stopped when its ledger or findings checks still fail after retries.
- `/cdk:review-github-pull-request` requests changes again when a blocking finding remains but its latest review does not.
- `/cdk:review-gitlab-merge-request` reads the merge request's `.claude/rules/` files at its head commit.
- `/cdk:review-gitlab-merge-request` and `/cdk:open-gitlab-merge-request` check GitLab access for the URL's host when it differs from `origin`.
- The GitHub and GitLab review skills stop on unreadable review threads instead of misclassifying them.
- `/cdk:review-code-changes` also commits files that its accepted fixes deleted or renamed.
- `/cdk:open-gitlab-merge-request` lists every changed file when the GitLab MCP result is truncated.
- `/cdk:create-git-tag` and `/cdk:create-github-release` recognize CalVer versions with a zero-padded month, such as `2026.01.0`.
- `/cdk:update-changelog` suggests the next date version for a CalVer project, accepts its changelog, and checks pre-release order.
- `/cdk:triage-github-project-items` triages only the linked item when you give it a board item link.
- `/cdk:manage-github-project-items` verifies writes to items beyond the first 100 on a board.
- `/cdk:refine-github-project-backlog` skips the issue search, and says so under `Open:`, when no GitHub `origin` exists.
- `/cdk:setup-linters` detects the monorepo package from the directory you start in.
- `/cdk:setup-formatters` and `/cdk:setup-linters` find the right package when the start directory is reached through a symlink.
- `/cdk:setup-formatters` and `/cdk:setup-linters` let you skip a file type with no known tool, and skip it under `--yes`.
- `/cdk:setup-graphify` adds `.gitignore` negations again when a later `graphify-out/*` line would override them.
- `/cdk:setup-spec-kit` no longer stops headless runs with nothing to ask, or reports `nothing-to-do` after a failed extension plan.
- `/cdk:upgrade-dependencies` no longer stops headless runs without `--yes` when no question is needed.
- `/cdk:setup-devcontainer` lists extensions that do not fit its question limit under `Open:`.
- `/cdk:update-editorconfig` reads file names with non-ASCII characters correctly.
- `/cdk:update-readme` works with Windows drive paths and writes component output as UTF-8.

### Security

- `/cdk:build-dockerfile` refuses unsafe Dockerfile paths, including symlinks that resolve outside the repository.
- The review skills cite deleted files that may hold secrets by path only, never quoting their contents.
- `/cdk:review-gitlab-merge-request` rejects a merge request URL with unsafe characters before using it in a command.

## [0.17.2] - 2026-12-28

### Added

- `/cdk:address-github-pull-request-review` and `/cdk:address-gitlab-merge-request-review` accept an optional `--threads <ids>` to work on only the listed threads.
- `/cdk:build-gitlab-ci` lists, by name only, the CI/CD variables you must set in project or group settings.
- The GitHub project skills (manage, manage items, refine, report, and triage) accept a board link to one item.

### Changed

- The GitHub and GitLab review skills send their fix step only their own open threads, leaving accepted or disputed ones to you.
- `/cdk:review-code-changes` and the GitHub and GitLab review skills review deleted files from their removed lines instead of skipping them.
- `/cdk:review-gitlab-merge-request` and `/cdk:address-gitlab-merge-request-review` now need an authenticated `glab`, even when the GitLab MCP server works.
- `/cdk:review-github-pull-request` and `/cdk:review-gitlab-merge-request` skip the nit pass after a fix round has pushed commits.
- `/cdk:review-code-changes` and both address-review skills no longer stop on a check that already failed before their fixes.
- `/cdk:address-open-items` leaves files modified before the run out of its commit and lists them under `Open:`.
- `/cdk:merge-gitlab-merge-request` never deletes a protected or default source branch, and stops if only `glab` could merge despite forced removal.
- `/cdk:switch-branch` asks before unstaging would drop staged content, and stops instead under `--yes`.
- `/cdk:open-github-pull-request` and `/cdk:open-gitlab-merge-request` never push a protected branch, and stop when a push fails.
- `/cdk:create-github-issue` and `/cdk:create-gitlab-issue` never set assignees or milestones from a template, and list them under `Open:`.
- `/cdk:build-docker-swarm-compose` adds no hardening you did not ask for when updating a stack, and lists missing required settings under `Open:`.
- `/cdk:build-docker-compose` and `/cdk:build-docker-swarm-compose` use a new service key order.
- `/cdk:build-docker-swarm-compose` no longer writes the service `restart` field or new `depends_on` entries, which `docker stack deploy` handles differently.
- `/cdk:build-skill` no longer asks how complex a new skill is, and adds a round limit to every loop it builds.
- `/cdk:build-skill` now stops without Python 3.12 or later, instead of checking the skill by hand.
- `/cdk:build-skill` and `/cdk:build-subagent` write a renamed target at its new path and leave the old one for you to remove.
- `/cdk:build-skill`, `/cdk:build-subagent`, `/cdk:draft-prompt`, and `/cdk:refine-github-project-backlog` stop under `--yes` when given nothing to work on.
- `/cdk:audit-skill` and `/cdk:audit-subagent` offer only fixes that stay in the target and keep its job, name, and scope.
- `/cdk:setup-formatters` and `/cdk:setup-linters` end with `Result: stopped` when an install or config write fails.
- `/cdk:setup-linters` turns off conflicting rules for every formatter it finds, asking only when two format the same file type.
- `/cdk:setup-laravel-api` and `/cdk:setup-nextjs-app` stop before moving files when the repo holds another app's `composer.json` or `package.json`.
- `/cdk:setup-husky` keeps a project's lower commit header limit, and choices named in your request override existing hook settings.
- `/cdk:setup-local-sonarqube`'s setup script rejects unknown flags instead of ignoring them.
- `/cdk:update-dependabot` changes an existing entry's schedule, groups, cooldown, or prefix only when your request names a new value.
- `/cdk:update-rules` under `--yes` no longer removes, moves, or combines repeated instructions; it lists them under `Open:`.
- `/cdk:triage-github-project-items` no longer reads or sets milestones or issue types, or suggests assignees from CODEOWNERS or merged changes.
- `/cdk:run-spec-kit` adds tasks instead of editing code while addressing open items, and stops when a Spec Kit step fails.

### Fixed

- `/cdk:merge-github-pull-request` stops before a merge that would make GitHub auto-delete a protected head branch.
- `/cdk:review-code-changes` never approves when every changed file was skipped, and ends as stopped with `nothing reviewable`.
- `/cdk:review-github-pull-request` no longer approves with unread review threads, and no longer counts an approval of an older commit.
- `/cdk:review-github-pull-request` and `/cdk:review-gitlab-merge-request` re-review missed files later, instead of marking a partly reviewed commit as done.
- `/cdk:review-code-changes` commits both sides of a rename and the other files its accepted fixes changed.
- `/cdk:address-github-pull-request-review` reads a review thread's newest comment even past 20, and lists longer threads under `Open:`.
- Both address-review skills retry an unresolved blocking thread when its claimed fix is missing.
- `/cdk:address-open-items` no longer commits or pushes when a goal is unmet or a check newly fails.
- `/cdk:switch-branch` stops when it cannot check `origin`, instead of treating the branch name as free.
- `/cdk:delete-branches` reads every page of protected branches, so a protected branch is not offered for deletion.
- `/cdk:open-gitlab-merge-request` reads every page of a large merge request's diff and changed files.
- `/cdk:open-github-pull-request` and `/cdk:open-gitlab-merge-request` include unpushed commits when they write an update's title and body.
- `/cdk:open-gitlab-merge-request` keeps a draft merge request as a draft when it updates the title.
- `/cdk:open-gitlab-merge-request` and `/cdk:create-gitlab-issue` use the bundled template when the project has no template folder.
- `/cdk:create-gitlab-issue`, given an issue URL, updates the issue in that project rather than in `origin`'s.
- `/cdk:create-github-release` checks up to 1,000 releases, not 30, before offering a tag as unreleased.
- `/cdk:build-docker-compose` and `/cdk:build-docker-swarm-compose` find `compose.yml`, and the Swarm skill validates the stack file on its own.
- `/cdk:setup-devcontainer` can pin service images that publish only `X.Y` tags.
- `/cdk:setup-dotnet-api` adds missing pieces directly to an existing solution, and a new scaffold now includes `.gitignore`.
- `/cdk:setup-nextjs-app` names the package after your folder and installs Playwright browsers before end-to-end tests.
- `/cdk:setup-formatters` finds the right monorepo package and ignores the `node_modules/` and lockfiles its own install creates.
- `/cdk:setup-graphify` no longer requires `graph.html` for a built graph, and finds its section in `AGENTS.md` or `.claude/CLAUDE.md`.
- `/cdk:update-changelog` accepts a changelog with no released version yet that states it follows Semantic Versioning.
- `/cdk:update-changelog` compares against the remote base branch and counts breaking changes when suggesting a release version.
- `/cdk:update-code-of-conduct`, `/cdk:update-contributing`, `/cdk:update-license`, and `/cdk:update-dependabot` work when started in a subdirectory.
- `/cdk:update-statusline` updates an existing `~/.claude/statusline.py` instead of copying its own script over it.
- `/cdk:manage-github-project` keeps completed iterations when changing iterations, and asks before replacing them even under `--yes`.
- `/cdk:manage-github-project-items` no longer reports the issue or pull request you are adding as its own duplicate.
- `/cdk:report-github-project` reads each item's last update time, so stale items can be identified.
- `/cdk:upgrade-dependencies` reverts a package whose install fails, restoring its manifest and lockfile.
- `/cdk:audit-code-security` stops re-invoking the fixer after you cancel.
- `/cdk:setup-spec-kit` and `/cdk:run-spec-kit` name `specify integration upgrade claude` when Claude is integrated but skills are missing.
- `/cdk:build-github-action` keeps unresolved versions and pins under `Unverified:` instead of trying to fix them.

### Security

- The GitHub and GitLab open, review, and merge skills stop or skip on branch names that are unsafe in a shell command.
- `/cdk:create-github-release` and `/cdk:open-gitlab-merge-request` no longer pre-approve every form of `git remote`, `git log`, or `git diff`.
- `/cdk:build-docker-compose` and `/cdk:build-docker-swarm-compose` never read `.env*` files, even ones you name.
- `/cdk:setup-formatters`, `/cdk:setup-husky`, `/cdk:update-gitignore`, and `/cdk:upgrade-dependencies` quote or reject unsafe repo-derived names.
- `/cdk:audit-skill` pre-approves file writes only inside its backup folder, not anywhere.
- `/cdk:update-gitignore` reviews every ignore candidate, so a long list no longer drops an untracked secret file.

## [0.17.1] - 2026-12-28

### Added

- `/cdk:commit-push-changes` commits your uncommitted changes, or only the files or folders you name, then pushes the branch to origin.
- `/cdk:commit-push-changes` turns an exclusion such as "except notes.md" into the remaining files, and asks or stops for a staged-only request.

### Changed

- `/cdk:commit-changes` stops during an unfinished merge, rebase, cherry-pick, or revert instead of unstaging it.
- `/cdk:commit-changes` never resets, rebases, or amends a commit; it reports a mistaken one under `Open:`.

### Fixed

- `/cdk:commit-changes` and `/cdk:push-commits`, run by another skill, go on with that skill's next step after their report.
- `/cdk:commit-changes` asks before committing when a project rule requires a question, and stops instead under `--yes`.
- `/cdk:commit-changes` writes subject-only commit messages, even when the session asks for an attribution trailer.
- `/cdk:commit-changes` in a cloud session with no signing key commits unsigned and says so, unless `commit.gpgsign` is `true`.
- `/cdk:commit-changes` keeps a file's already staged hunks when it splits that file across commits.
- `/cdk:commit-changes` can commit the removal of a leaked key, because its secret scan reads only added lines.
- `/cdk:commit-changes`, grouping changes without its subagent, no longer reads `.env` or key files.
- `/cdk:commit-changes` prints each file it edits after a hook failure, stays within that commit's files, and lists the edits under `Open:`.
- `/cdk:commit-changes` can unstage and commit in a repository that has no commits yet.
- `/cdk:commit-changes` single-quotes every file name it puts in a command, so a name is never run as shell code.
- `/cdk:push-commits` also triggers on "push my commits", "push this branch", or a bare "push".
- The commit message hook that `/cdk:setup-husky` installs no longer reports an over-long header twice when commitlint's limit is 72 or lower.
- `/cdk:push-commits`, asked to force, declines without printing a force-push command for you to run.
- Short requests to write a Dockerfile, a Compose file, a skill, or a project rule now load the matching skill.

## [0.17.0] - 2026-12-25

### Added

- `/cdk:build-workflow-skill` turns a workflow you repeat in the current and past sessions into a skill; it reads the project's local Claude Code transcripts.
- `/cdk:build-format-lint-hooks` builds project `PostToolUse` and `Stop` hooks that format and lint your files and send lint errors back to Claude.
- `/cdk:build-hook` writes a unit test for the hook when your request or the project's rules ask for one.

### Changed

- `/cdk:build-hook` replaces a hook handler your request asks it to update, keeping its other steps and checks, instead of adding a second one.
- `/cdk:build-hook` ends as stopped when it cannot keep the steps and checks of a handler it was asked to replace.
- `/cdk:build-hook` ends as stopped when a test you asked for, for a script it wrote, is missing or still fails.
- `/cdk:build-hook` lists a script it wrote without a test under `Open:`.

### Removed

- Breaking: remove every plugin hook, leaving only skills and subagents; to keep a behavior below, add your own hook, for example with `/cdk:build-hook`.
- Sessions no longer receive the date and time line or the "Project instructions found" notice.
- Files Claude edits are no longer formatted and linted after each edit.
- Changed file types are no longer formatted and linted across the repository when a turn ends.
- `cdk:plan-implementer` is no longer blocked from finishing while its `Proof:` exit codes are missing or failing.
- `/cdk:implement-spec` and skills that edit through it also run no formatter or linter, so without your own hooks or CI nothing formats or lints those edits.

### Fixed

- `/cdk:update-readme` scoring no longer asks you to document values a project generates and saves itself, unless its docs tell you to set them.
- `/cdk:build-hook` writes a handler path inside the plugin or repo with `${CLAUDE_PLUGIN_ROOT}` or `${CLAUDE_PROJECT_DIR}`, never this machine's absolute path.
- `/cdk:build-hook` no longer asks which event to use when your request already names one.
- `/cdk:build-hook` goes on to its smoke run and report after writing the files, instead of ending at the write step.
- `/cdk:implement-spec` quotes file text from your arguments as written, so a path variable in it is not turned into this machine's path.
- `/cdk:implement-spec` runs its change verifier on every run that writes, including config-only runs and runs another skill started.
- `/cdk:implement-spec` runs a new test file with a matching test command, instead of always `node --test`.
- `/cdk:implement-spec` treats a `unittest` run that reports `Ran 0 tests` as not run, not only one that exits 5.
- A skill that calls another skill goes on to finish its own steps and report after that skill reports.
- A skill that calls `/cdk:implement-spec` lists that run's open items in its own report.
- `/cdk:build-skill` applies every audit finding through `/cdk:implement-spec`, never with its own edit.
- `/cdk:implement-spec` writes file contents with Edit or Write, never the shell, so your project's hooks see each change.
- `/cdk:build-hook --yes` stops with the reason when it would write a script and Python 3.12 or later is missing.
- `/cdk:implement-spec` outside a git repo no longer treats files it snapshotted as your uncommitted changes.
- `/cdk:implement-spec` asks before an approach edits a file with uncommitted changes, and never does so under `--yes`.
- `/cdk:implement-spec` writes no test when its caller says `Tests: none`.
- `/cdk:implement-spec` lists a goal it cannot prove under `Open:` instead of starting another round, except a goal with no test.
- `/cdk:implement-spec` reports `Stopped: 8: round cap` when the last round still has an unmet goal or a blocking finding.
- `/cdk:implement-spec` requires a documented manifest test, type check, or build script even without a `CLAUDE.md` entry.
- `/cdk:implement-spec` looks for git in the target folder, not only in the working directory.
- `/cdk:implement-spec` plans another round when its rename breaks a file outside the plan, or ends as stopped when it may not edit that file.
- `/cdk:implement-spec` asks before deleting a file git cannot restore, and keeps it and ends with `needs input` under `--yes`.
- `/cdk:implement-spec` ends with `needs input` when its clarify batches or question retries run out.

## [0.16.4] - 2026-12-23

### Added

- `/cdk:update-license` creates or updates the license as `LICENSE.md` from nine bundled texts and reports references that still name another license.
- `/cdk:update-contributing` creates or updates `CONTRIBUTING.md` from the setup, commands, commit rules, and pull request process the repository shows.
- `/cdk:update-code-of-conduct` creates or updates `CODE_OF_CONDUCT.md` from the bundled Contributor Covenant 3.0 with your reporting contact.
- The three new skills link their file from the README and never overwrite a symlink or a file that git cannot restore.

### Changed

- `/cdk:update-readme` links an existing license, `CONTRIBUTING.md`, or `CODE_OF_CONDUCT.md` file, including an untracked one, without asking about it first.

## [0.16.3] - 2026-12-16

### Changed

- `/cdk:audit-code` also keeps findings out of its write scope for `*.csproj`, `*.cmake`, `*.mk`, `build.sbt`, `Pipfile`, `Vagrantfile`, `Taskfile*`, and `conftest.py`, and for any file under `.github/workflows/`, `.husky/`, or `.circleci/`, unless you name that exact file; naming a folder such as `.github` does not unlock them.

### Fixed

- `/cdk:audit-code` with the `Entire codebase` scope lists a path that is untracked or ignored under `Open:` as outside the tracked list, instead of silently scoping nothing.

## [0.16.2] - 2026-12-16

### Changed

- `/cdk:audit-code` also keeps findings out of its write scope for `Jenkinsfile`, `Gemfile`, `*.gradle`, `*.gradle.kts`, `pom.xml`, `Cargo.toml`, `build.rs`, `CMakeLists.txt`, `tox.ini`, `noxfile.py`, `.pre-commit-config.yaml`, and `.gitlab-ci.yml`, because a fix there runs on every build or CI run.

### Fixed

- `/cdk:audit-code` accepts an untracked path that contains `(`, `)`, `[`, or `]`, such as a new `pages/[id].tsx`, instead of treating it as focus text. A path that is missing or ignored by `.gitignore` is still listed under `Open:` as focus text.

## [0.16.1] - 2026-12-15

### Changed

- `/cdk:audit-code` no longer applies fixes to build and script files (shell scripts, `Makefile`, `Dockerfile*`, `package.json`, `pyproject.toml`, and similar). A finding there is listed under `Open:` with its fix, unless you name that exact path in the arguments.
- `/cdk:audit-code` drops tracked `vendor/` and `node_modules/` files and binary files (images, fonts, archives, `.pdf`) from the scope and lists them under `Open:`, so they no longer count toward the 60-file cap.
- The `/cdk:audit-code` reviewers exclude sensitive-named files from Grep and discard any hit from one, so such a hit never enters their context.

### Fixed

- `/cdk:audit-code` accepts tracked paths that contain `(`, `)`, `[`, or `]`, such as `app/(auth)/page.tsx` and `pages/[id].tsx`. Its git commands send each path as a quoted literal pathspec, so `[id]` is never read as a glob.
- `/cdk:audit-code` explains its step-4 stop correctly: a changed scoped file means the findings were judged on content that no longer exists, and a fix could also overwrite your edit.

## [0.16.0] - 2026-12-15

### Added

- `/cdk:audit-code` audits code for red flags, potential issues, performance problems, misconfigurations, and improvements across a git diff, recent changes, or the whole codebase, then fixes the blocking findings through `/cdk:implement-spec` in up to 3 rounds. Scope it with `diff`, `recent`, or `all`, paths, and focus text; without a scope word it asks once, and `--yes` takes the recommended one and lists it under `Open:`.
- `/cdk:audit-code` stops before fixing when a scoped file changed since it was reviewed, so a fix never overwrites your edit. It never reads sensitive-named files, never commits or pushes, and lists `nit` and `question` findings under `Unaddressed:` instead of fixing them.

### Changed

- Breaking: `/cdk:build-docker-compose` now writes plain Compose only (Compose / DevContainer) and no longer asks for a target. A Swarm stack request stops with a pointer to `/cdk:build-docker-swarm-compose`.

## [0.15.2] - 2026-12-08

### Added

- `/cdk:build-docker-swarm-compose` writes, improves, or reviews a hardened Docker Swarm stack file for `docker stack deploy`. Every service drops all capabilities and gets back only the ones the image's docs state it needs, every image is pinned to the latest stable exact tag, and each secret and config keeps a stable key but is named `<key>_<first 12 characters of a content hash variable>`, so changed content creates a new Swarm secret instead of failing the deploy.

### Changed

- `/cdk:setup-linters` no longer writes `document-start: disable` to `.yamllint.yaml`, whichever YAML formatter the repo uses; the rule stays at the yamllint default.

## [0.15.1] - 2026-12-06

### Added

- Cloud sessions such as Claude Project threads are now recognized (`CLAUDE_CODE_REMOTE=true`). Local sessions behave exactly as before.
- `open-github-pull-request`, `review-github-pull-request`, `address-github-pull-request-review`, `merge-github-pull-request`, `create-github-issue`, and `update-changelog` list `gh api` REST rows to use in a cloud session, where the GitHub MCP tools are missing and `gh pr`, `gh issue`, and GraphQL are refused. Admin bypass has no REST route, so a cloud merge stops with a reason instead.

### Changed

- In a cloud session, which has no commit signing key, `commit-changes`, `rebase-onto`, and `push-commits` continue with unsigned commits and list them under `Open:` instead of stopping. The `check_signing.py` script reports the failed checks as `warnings` with `cloud: true`.
- In a cloud session, `push-tags`, `create-git-tag`, `create-github-release`, `setup-git`, `update-statusline`, and the five GitHub Projects skills stop at the start with `Stopped: 1: cloud session: <reason>`, since a cloud session cannot push tags, write releases, use the GraphQL API, or keep user-level settings.
- `switch-branch` skips the push in a cloud session, because only the session's own branch can be pushed there.

## [0.15.0] - 2026-12-06

### Changed

- Fourteen skills can now be started by Claude itself, not only typed by you: `setup-formatters`, `setup-linters`, `setup-git`, `setup-husky`, `setup-devcontainer`, `setup-graphify`, `setup-local-sonarqube`, `setup-dotnet-api`, `setup-laravel-api`, `setup-nextjs-app`, `setup-spec-kit`, `run-spec-kit`, `assess-spec-kit-idea`, and `fix-spec-kit-bug`. This lets them run in sessions where slash commands are not available, such as Claude Project threads. Each still acts only when you ask for it, and keeps its plan, confirmation, and `--yes` rules.
- `update-statusline` stays explicit-only, because it edits your user-level Claude Code settings.

## [0.14.0] - 2026-12-06

### Changed

- Breaking: every script the plugin ships and runs now requires Python 3.12 or newer, up from 3.9. The plugin hooks launcher (`hooks/run-python.sh`) and the Python check in every skill with a script now stop with `Python 3.12+ is required` when `python3` is older, and the skill `compatibility` notes say 3.12. Python 3.9 and 3.10 are past end of life.
- The scripts use current Python idioms where `ruff` asked (`TimeoutError`, `zip(strict=True)` and other `UP` fixes); script flags, output, and exit codes are unchanged.
- Repository tooling: `ruff` now targets Python 3.12, `requires-python` is `>=3.12`, the README and project rules say 3.12, and `lint.yml` and `release.yml` check that the runner's `python3` is 3.12 or newer before they install the tools.
- `yamlfmt` stays at v0.21.0, which is still the latest release.

## [0.13.3] - 2026-12-06

### Changed

- Repository tooling and project rules only; no skill, agent, or hook behavior changes.
- `.claude/rules/python.md` now records the Python standards the repo follows (PEP 8, PEP 257, PEP 484 and 585 typing on 3.9, the Ruff rule families, pytest strict mode, and the Python 3.9 and 3.10 end-of-life dates), and `.claude/rules/plugin.md` now records the Claude Code plugin and marketplace rules (manifest, layout, paths, reserved names, validation).
- Rule conflicts fixed: `plugin.md` named a validator agent that this repo does not have and now uses `claude plugin validate --strict .`, the test rules live only in `tests.md`, and leftover Node-migration wording is gone from `python.md`.
- `ruff` now also checks the `A`, `FA`, `FURB`, `ISC`, `PIE`, `T10`, `TID`, `ERA`, `RET`, and `LOG` rule families, and pytest fails on an unregistered marker or a config typo.
- Development dependencies upgraded: `audit-ci` 7.1.1, `markdownlint-cli2` 0.24.2, and `prettier` 3.10.2.

## [0.13.2] - 2026-12-06

### Changed

- Repository tooling only: the Markdown, frontmatter, and workflow policy tests moved from Node.js `node:test` to pytest, so `npm test` now runs only `pytest`; no skill, agent, or hook behavior changes.
- `npm run lint` no longer runs ESLint; Python is linted and formatted with `ruff` only.

### Removed

- ESLint and its config, `jsconfig.json`, and the `typescript-lsp` setting, because the repository has no JavaScript left.

## [0.13.1] - 2026-12-06

### Changed

- GitHub Actions: `lint.yml` and `release.yml` now install `ruff` 0.17.6 and `pytest` 9.2.0, matching `requirements-dev.txt`, and use `actions/setup-node` v7.2.0; no skill, agent, or hook behavior changes.

## [0.13.0] - 2026-12-05

### Changed

- Breaking: every script the plugin ships and runs is now Python 3.9+ on the standard library, replacing the Node.js scripts. This covers the skill scripts, the `/cdk:setup-husky` hook assets, the `/cdk:update-statusline` and `/cdk:build-hook` templates, and the plugin hooks, which now start through `hooks/run-python.sh`. Python 3.9 or newer with `python3` on `PATH` is now required; Node.js stays required only for the npm tools that `/cdk:setup-husky`, `/cdk:setup-formatters`, `/cdk:setup-linters`, and `/cdk:setup-nextjs-app` set up. Script command-line flags, output, and exit codes are unchanged apart from stricter argument errors (a flag without its value is now a usage error).
- Every skill with a script now runs `python3 --version` first and stops with the reason when Python 3.9+ is missing. When Python is missing, the plugin hooks print one `cdk` line to stderr and do nothing else.
- `/cdk:update-statusline` now installs `statusline.py` and sets the status line command to `python3`.
- `/cdk:setup-husky` now installs `commit_msg.py` and `post_commit.py` and runs them with `python3`; commitlint still runs through Node.js.
- `/cdk:build-hook` now generates Python hooks that run with `python3`, and its step timeouts are in seconds.
- Several skill descriptions now name more of the phrases that should invoke them: `commit-changes`, `create-git-tag`, `push-tags`, `rebase-onto`, `setup-formatters`, `switch-branch`, `update-editorconfig`, `update-gitignore`, `update-readme`, and `update-rules`.
- GitHub Actions: `lint.yml` and `release.yml` install `ruff` and `pytest` and run the Python tests, `tag-release.yml` and `release.yml` build release notes with Python, and Dependabot now also checks the `pip` dependencies.

### Removed

- `/cdk:setup-devcontainer` no longer probes for Node.js, because its JSON check runs in Python.

## [0.12.6] - 2026-12-05

### Fixed

- `/cdk:push-commits` now states that a current branch missing from `origin` is a normal case: a failing `upstream` check is expected, not a stop, and the push uses `push-upstream` to create the remote branch and set the upstream. The summary says when it creates the remote branch, and a new eval case, `new-branch-no-remote`, covers it.

## [0.12.5] - 2026-12-05

### Fixed

- The marketplace entry for `cdk` in `.claude-plugin/marketplace.json` now uses `"source": "./"` instead of `"."`, matching the relative-path form that claude.ai's marketplace sync documents, to clear the "1 plugin failed validation" message when adding the repository as a marketplace in claude.ai; no skill, agent, or hook behavior changes.

## [0.12.4] - 2026-12-05

### Changed

- Merging to `main` now creates the annotated version tag and publishes the GitHub release automatically through GitHub Actions, so a release no longer needs a manual tag push; the release notes still come from the `CHANGELOG.md` section.
- The local language-server marketplace under `.claude/lsp-marketplace/` is no longer tracked in the repository; each developer keeps their own copy.

## [0.12.3] - 2026-12-05

### Fixed

- Adding the repository to claude.ai (Add marketplace or Upload plugin) no longer fails validation with "Zip must contain exactly one plugin.json. Found 2." The unshipped local LSP plugin under `.claude/lsp-marketplace` is now defined inline in its `marketplace.json`, so the repository holds one `plugin.json`; no skill, agent, or hook behavior changes.

## [0.12.2] - 2026-12-05

### Security

- Development dependency `minimatch` is updated to 11.0.10 to clear GHSA-c859-jr93-m5j4, GHSA-cf2h-pxjq-68xw, and GHSA-hqmv-qgp3-jx75, so `npm run audit` passes again; no skill, agent, or hook behavior changes.

## [0.12.1] - 2026-12-01

### Security

- Development dependency `cross-spawn` is updated to 7.1.2 to clear GHSA-ghv9-86vm-4v8m; no skill, agent, or hook behavior changes.

## [0.12.0] - 2026-11-30

### Changed

- `/cdk:delete-branches` no longer leaves a branch that `git branch -d` rejects as not fully merged (for example a squash-merged branch). It now asks per branch: Force delete runs `git branch -D` once, Keep reports the branch as skipped. Anything that relied on the skill never forcing a delete now sees a Force delete question; `--yes` still selects no branch and never forces.

## [0.11.5] - 2026-11-30

### Fixed

- The GitHub Projects skills accept a project URL that ends in `/views/N` and no longer take option ids from user input.
- `/cdk:manage-github-project` stops on a single-select option name containing a comma, which `gh project field-create` cannot represent.
- `/cdk:refine-github-project-backlog` searches the open issues of the item's own repository for duplicates instead of always using the current one.

## [0.11.4] - 2026-11-29

### Added

- `/cdk:manage-github-project` creates or updates a GitHub Projects v2 board: title, description, readme, visibility, custom fields, single-select options, views, and the linked repository.
- `/cdk:manage-github-project-items` adds and updates board items with the `gh` CLI: draft items, linked issues or PRs, field values, and archive, with a duplicate check and a confirmation before each write.
- `/cdk:triage-github-project-items` proposes priority, assignee, status, and other fields for untriaged board items (empty Status or Priority), then applies the changes you confirm in batches.
- `/cdk:refine-github-project-backlog` turns a rough request or vague item into a Bug, Task, or Feature story with a short title and checkable acceptance criteria, and proposes splits for oversized items.
- `/cdk:report-github-project` builds read-only reports from a board (status counts, items by assignee or priority, stale, blocked, and sprint progress) and drafts a status update that is never posted.

## [0.11.3] - 2026-11-29

### Changed

- The review-parity test destructures `ownPhrase` in its loop and the project rules' wording is tightened; no skill, agent, or hook behavior changes.

## [0.11.2] - 2026-11-29

### Changed

- The policy, review-parity, release-state, failure-handler, and statusline tests follow the Arrange, Act, Assert layout more closely; no skill, agent, or hook behavior changes.

## [0.11.1] - 2026-11-29

### Changed

- `/cdk:audit-skill` pre-approves `Write` for its step 6 scratchpad backup, so backing up a file before an approved fix no longer prompts.

## [0.11.0] - 2026-11-29

### Added

- A `SubagentStop` hook blocks `cdk:plan-implementer` from finishing until its report has a `Proof:` line with no nonzero exit code (breaking); it lets the agent go on a second stop so it never loops.
- `/cdk:address-github-pull-request-review` and `/cdk:address-gitlab-merge-request-review` take `--nits-only`, which fixes only `nit` and fix-bearing `question` items with no ask; the review skills pass it in one post-approval pass.
- `/cdk:address-open-items` works through the Open items a run reported: it fixes the clear ones, asks the rest in one batch, then commits through `/cdk:commit-changes` and pushes once through `/cdk:push-commits`.
- `/cdk:release-plugin` keeps per-step state in `.release/state.json`, takes `--resume`, and runs failure handlers (retry, lint, network backoff) before it stops.
- Every skill follows the running project's own instructions (`CLAUDE.md`, `AGENTS.md`, `.claude/rules/`) over its defaults, and never lowers a safety stop; `/cdk:build-skill` requires the same of the skills it builds.
- `/cdk:audit-skill` has an optional `O3` check that lists where a skill's defaults conflict with the working repo's project rules, under `Open:`.
- The SessionStart hook adds one advisory line when the working repo has project instructions.
- `/cdk:build-skill` warns when `Next:` comes before `Open:` in a skill's Output.
- `/cdk:implement-spec` can locate code and search for leftovers through the `cdk:codebase-explorer` subagent.
- The merge and open pull request skills read GitHub through read-only `gh-get` wrappers.
- `cdk:practices-reviewer` takes a `compose` kind that checks a Compose file against practices, and `/cdk:build-docker-compose` runs it when it reviews a file.

### Changed

- `cdk:plan-implementer` has no shell, lists the test assertions that pin what it edits, and reports `Proof:` as skipped, `Pinned:`, and `REQUIRES_REVIEW:` for any weakened assertion (breaking); `/cdk:implement-spec` runs `node --test` on the tests it reports, and callers that parse its return must read the new fields.
- `cdk:change-verifier` flags a diff that adds a write permission, a weakened or skipped assertion, a missing `REQUIRES_REVIEW:`, and a missing or failing `Proof:` exit code.
- The GitHub and GitLab review and address skills, and `/cdk:review-code-changes`, gate on `critical`, `major`, and `minor` findings (`nit` and `question` never gate) and re-review just the delta since the last review (breaking).
- `/cdk:run-spec-kit`, `/cdk:fix-spec-kit-bug`, and `/cdk:build-subagent` end a user Stop with `Result: stopped` (breaking).
- `cdk:change-analyzer` makes its `Groups:` line unambiguous, and `cdk:format-lint-analyzer` returns Bats files in their own list (breaking).
- `/cdk:setup-local-sonarqube` keeps an existing compose file and shows a diff, and `/cdk:setup-husky` skips the commitlint config when the message check is skipped (breaking).
- `/cdk:create-github-release` needs an existing signed tag already pushed to `origin`, never passes `--target`, and otherwise stops with `tag missing`.
- `/cdk:build-github-action` writes a standalone action's README and CHANGELOG through `/cdk:update-readme` and `/cdk:update-changelog`.
- The address-review skills sign the rebase and stop before the push when a replayed commit is unsigned.
- The `setup-husky` commit rules say subject line only.
- Skills print `Open:` before `Next:`, and several skills' `allowed-tools` are trimmed to the tools they use.
- The analyzer subagents run on Sonnet instead of Haiku.
- `cdk:change-verifier`, `cdk:code-reviewer`, `cdk:conflict-analyzer`, and `cdk:security-reviewer` run on Sonnet instead of Opus; `cdk:implementation-planner` stays on Opus.
- `/cdk:review-code-changes` fixes `critical`, `major`, and `minor` findings right after the review and re-judges only the reported items on later rounds; with no file changed by the fix it stops with `no fix applied` instead of re-reviewing, and it no longer keeps fix memory. After approval it fixes open `nit` and `question` findings once, with no further review; a `question` is fixed only when its evidence still matches and it names a concrete fix.
- `/cdk:review-github-pull-request` and `/cdk:review-gitlab-merge-request` now invoke the matching address skill after posting, so a checkout of the PR head or MR source branch gets fix commits pushed (up to 3 rounds), then re-judge only their own threads and resolve the fixed ones; a fork, a wrong branch, a dirty tree, or a protected head skips the fix and lists the open threads.
- `/cdk:update-statusline` installs a status line that also shows context window and auto-compact usage, with model and effort colors.
- `/cdk:setup-dotnet-api` no longer runs `dotnet format --verify-no-changes`; it verifies with `dotnet build -warnaserror` and `dotnet test`.
- The address-review skills list an unfixed minor or nit under `Skipped:` and post no reply to it.

### Fixed

- Many skills now print `Stopped:` on every stop path, stop under `--yes` instead of guessing, and name the failing step, across the setup, spec-kit, issue, review, rebase, tag, and upgrade skills.
- `word-count` rejects unsafe `--file` paths, `/cdk:delete-branches` pages the GitLab listing and rejects encoded dots, and the review thread filters match bot logins.
- `/cdk:update-readme` now lists every plugin component, not just the first 30, and rewrites rows whose purpose differs from the component's own description.
- The review skills no longer approve over pushed code they have not reviewed, and the nit pass reviews the delta it just fixed.
- The GitLab review and address skills read every page of discussions through `glab-get.mjs --pages` instead of stopping at the first page.
- `/cdk:create-github-release` lists tags that are not yet released, and `/cdk:setup-husky` rejects a `package.json` that is not valid JSON.
- `/cdk:release-plugin` keeps its failure retry counts in `.release/state.json`, so the cap of 2 holds across `--resume`.
- The project commit gate also blocks `-n`, `HUSKY=0`, `core.hooksPath`, and `commit.gpgsign=false`, ignores those words inside a quoted `-m` message, and exits 2 on an unexpected error.
- Many setup, update, build, audit, and spec-kit skills have clearer steps, corrected commands, and tighter evals from a full audit.

## [0.10.0] - 2026-11-24

### Added

- `/cdk:build-skill` and `/cdk:build-subagent` take a plugin directory with no new purpose and update or improve every skill or subagent in it, one at a time, with one combined report.
- The `validate-skill` script warns when a skill name part is vague.

### Changed

- `/cdk:audit-skill` and `/cdk:audit-subagent` audit against a Pass / Fail / Not checked checklist and score each category 1–5 for information only (breaking); the 100-point rubric and its gates are gone.
- `/cdk:audit-skill` and `/cdk:audit-subagent` take `--report-only` in place of `--score-only` (breaking); it prints the checklist report with no score, question, edit, or backup, and the old flag no longer works.
- `/cdk:audit-skill` and `/cdk:audit-subagent` take one skill or subagent file, or a plugin directory, and fix only the Fails you approve, then re-audit once (breaking); the multi-round fix loop is gone.
- `cdk:rubric-scorer` takes the `skill-checklist` and `subagent-checklist` kinds in place of `skill-audit` and `subagent-audit` (breaking); callers must pass the audit report with the rubric path and the target.
- `/cdk:build-subagent` checks the written subagent with `/cdk:audit-subagent --report-only` and fixes each Fail through `/cdk:implement-spec`, ending with `Stopped: 9: audit fail` when one is left.
- `/cdk:audit-subagent` flags a `disallowedTools` entry with a specifier as removing the whole tool, an unresolvable `tools` list, and `memory` on a read-only agent, and it treats `Agent(type)` in `tools` as unrestricted spawning.
- `/cdk:audit-subagent` checks `autoCompactWindow`, `permissionMode`, a self-check step before the return, whether the job fits a subagent, and a status with `file:line` evidence in the return, and it reports one row per check.
- `/cdk:audit-subagent` labels the name charset, filename, description length, and `model` and `effort` rules as house rules, and notes that a project or personal agent overrides a plugin agent of the same name.
- `/cdk:build-subagent` reference lists `propose_skills` and the plan-mode tools as removed from subagents, and says frontmatter hooks accept every hook event (`Stop` runs as `SubagentStop`).
- The `check-agent` script allows a subagent description of up to 400 characters.
- Skills no longer pre-approve `git -C` rules or unscoped `git ls-remote` and `gh api` calls in `allowed-tools`, so those calls ask first.

## [0.9.8] - 2026-11-23

### Added

- The `validate-skill` and `check-agent` scripts reject a frontmatter value that holds a colon and space without quotes.
- The `validate-skill` script warns when a skill's `## Output` has no fenced block labelled `Example:`.

### Changed

- `/cdk:build-dockerfile`, `/cdk:build-docker-compose`, `/cdk:build-github-action`, `/cdk:build-github-workflow`, `/cdk:build-gitlab-ci`, `/cdk:build-hook`, `/cdk:setup-devcontainer`, and `/cdk:upgrade-dependencies` write through `/cdk:implement-spec` with a brief of their own.
- `/cdk:setup-devcontainer` removes only the test project's containers and network after its test, never its volumes.
- `/cdk:upgrade-dependencies` skips a pip install when no virtual environment is active, lists it under `Open:`, and reports that project's checks as skipped.
- `/cdk:audit-skill` ends with `Stopped: 9: declined` or `Stopped: 9: no fix` and lists the unfixed blocking rows under `Open:`.
- `/cdk:build-github-action` pre-approves only named `git ls-remote` and `gh api` reads instead of every `repos/*` request.
- `/cdk:build-gitlab-ci` lists an image tag above the project's declared major under `Open:` and looks up the newest tag of the declared major.

### Fixed

- `/cdk:implement-spec`, `/cdk:setup-dotnet-api`, `/cdk:setup-laravel-api`, `/cdk:update-editorconfig`, and the `cdk:implementation-planner` agent quote their description so the frontmatter parses as YAML.
- `/cdk:build-gitlab-ci` lists a Docker Hub tag found after the page cap stopped the search under `Unverified:`, since a higher tag may exist.

## [0.9.7] - 2026-11-22

### Added

- `/cdk:implement-spec` reviews the plan before any edit and revises it for issues, red flags, redundancy, misconfiguration, and enhancements.
- `/cdk:implement-spec` reviews each changed file after the first implementation and fixes what it finds inside the planned files.
- `/cdk:implement-spec` fixes the minor findings, deviations, and unmet self-checks that stay in the planned files, then re-verifies once.

### Changed

- `/cdk:implement-spec` grounds each fix in repo evidence or official docs before applying it, and does not apply a fix it cannot verify.
- `/cdk:implement-spec` sends a fix pass that ends on the fix cap or no progress back to the planner instead of stopping the run.
- `/cdk:implement-spec` reports a secret found in review by file, line, and kind of secret, never by its value.

## [0.9.6] - 2026-11-14

### Changed

- `/cdk:build-skill` no longer asks an invocation question and never adds `disable-model-invocation` or `user-invocable` to a built skill.
- `/cdk:build-skill` ends a side-effect skill's description with "Use only when the user explicitly asks to <action>." so it is not auto-invoked on a loose match.
- `/cdk:audit-skill` no longer scores invocation flags or proposes adding or removing them.
- `/cdk:audit-skill` and `/cdk:audit-subagent` fix only the blocking items of an accepted target and report its other items under `Residual:`.
- `/cdk:build-skill` and `/cdk:build-subagent` keep fixing after an accepted rescore while a blocking verified fix remains, within the round cap.
- `cdk:rubric-scorer` scores only the `skill-audit`, `subagent-audit`, `readme`, and `project-instructions` kinds.

### Removed

- The `validate-skill` script's `side-effect-invocation` warning for skills whose `allowed-tools` can write without `disable-model-invocation: true`.

## [0.9.5] - 2026-11-14

### Changed

- `/cdk:merge-github-pull-request` skips the branch-cleanup question when the repository already deletes merged branches, and reports `Branch: deleted (host setting)`.
- `/cdk:setup-formatters` and `/cdk:setup-linters` now configure Prettier with `proseWrap: never` and a Markdown lint setup that expects unwrapped prose.

## [0.9.4] - 2026-11-14

### Changed

- `/cdk:commit-changes` always scans the content of a `.env.example` for secret patterns and leaves a file that matches unstaged.

### Fixed

- `/cdk:commit-changes` no longer excludes `.env.example` by name, so the template file is committed like any other config file.
- `/cdk:commit-changes` reports a secret hit in the tracked diff that names no file as an open item instead of guessing a path.

## [0.9.3] - 2026-11-09

### Changed

- `/cdk:audit-skill` and `/cdk:audit-subagent` run at most 2 rounds with no extension, rank each item by severity so only blocking ones start another round, and stop when the blocking count does not fall.
- `/cdk:audit-skill` and `/cdk:audit-subagent` remember non-blocking items already tried in a settled memory, so a negligible leftover is reported once.
- `/cdk:audit-skill` and `/cdk:audit-subagent` brief their scorers and researchers to spawn no subagent, and treat fetched pages as data.

### Fixed

- `/cdk:audit-skill` and `/cdk:audit-subagent` no longer pre-approve `git -C` reads, which could run a program through a git option without a prompt.
- `/cdk:audit-skill` and `/cdk:audit-subagent` check the full path and line number before hashing a settled-memory row, so a hostile file or directory name never reaches the shell.

## [0.9.2] - 2026-11-09

### Changed

- `/cdk:review-github-pull-request` and `/cdk:review-gitlab-merge-request` write thread bodies in plain English with no `Impact:` or `Fix:` labels.
- `/cdk:review-gitlab-merge-request` revokes its approval first and approves last, after the summary is posted, so a stop never leaves a stale approval.
- `/cdk:implement-spec` ends a fix pass that makes no progress and re-enters step 8 instead of stopping at once.
- `/cdk:address-github-pull-request-review` and `/cdk:address-gitlab-merge-request-review` report a skipped verification with any reason, not only a missing test command.

### Fixed

- `/cdk:review-github-pull-request` and `/cdk:review-gitlab-merge-request` re-read each fixed or obsolete thread and carried item before resolving it; one the code does not show stays open.
- `/cdk:address-gitlab-merge-request-review` asks for clarification on an unclear comment or one from an untrusted author instead of implementing it.
- `/cdk:audit-skill`, `/cdk:audit-subagent`, and the address skills no longer prompt for the repo-root and status reads.

## [0.9.1] - 2026-11-09

### Added

- `/cdk:review-code-changes` rates each finding `critical`, `major`, `minor`, `nit`, or `question` and commits its fixes through `/cdk:commit-changes`.
- `/cdk:review-github-pull-request` and `/cdk:review-gitlab-merge-request` label each thread with a severity; `critical`, `major`, and `minor` gate approval, `nit` and `question` do not.
- `/cdk:review-github-pull-request` and `/cdk:review-gitlab-merge-request` resolve their own addressed threads and approve when none is left.
- `/cdk:implement-spec` runs the repo's checks once before editing and flags a missing edge-case test or an assertion that passes without the change.
- `/cdk:implement-spec` skips the planner when a calling skill's spec fixes the approach and lists its goals and files.

### Changed

- `/cdk:review-code-changes` re-reviews only the delta for 3 rounds with no extension, then fixes `minor` findings once.
- A re-review of a PR or MR keeps only `critical` and `major` findings.
- `/cdk:address-github-pull-request-review` and `/cdk:address-gitlab-merge-request-review` fix every fixable item in one `/cdk:implement-spec` call and spawn no subagent themselves.

## [0.9.0] - 2026-11-08

### Added

- `/cdk:audit-skill` and `/cdk:audit-subagent` take `--score-only`, which scores and reports every item under `Open:` with its fix and never edits.
- `/cdk:audit-skill`, `/cdk:audit-subagent`, `/cdk:review-code-changes`, `/cdk:update-readme`, and `/cdk:update-rules` list negligible items under `Waived:`; a waived item is never fixed or counted as open.
- `/cdk:implement-spec` runs without git, taking a target directory and a write scope from its caller and snapshotting the scope as its baseline.

### Changed

- `/cdk:implement-spec` plans with `cdk:implementation-planner` and edits inline for at most 3 planned files; more than 3 go to `cdk:plan-implementer`, in parallel groups when the plan splits.
- `/cdk:build-skill`, `/cdk:build-subagent`, `/cdk:audit-skill`, `/cdk:audit-subagent`, `/cdk:review-code-changes`, `/cdk:update-readme`, and `/cdk:update-rules` make every write through `/cdk:implement-spec`.
- `/cdk:build-subagent` scores through `/cdk:audit-subagent --score-only` and spawns no subagent itself.
- `/cdk:build-skill`, `/cdk:build-subagent`, `/cdk:audit-skill`, `/cdk:audit-subagent`, `/cdk:review-code-changes`, `/cdk:update-readme`, and `/cdk:update-rules` ask `Extend 3 more rounds | Stop` at the 3-round cap; `--yes` stops and lists what is left under `Open:`.
- `/cdk:review-code-changes` no longer runs a closing review after the last round, and it waives every nitpick instead of fixing it.
- The skills that fix through `/cdk:implement-spec` keep their fix memories in Claude auto memory, never in the plugin directory, and run no formatter or linter.
- The `/cdk:implement-spec` verifier no longer runs the format check or lint for direct callers; repo hooks and CI own that.
- `/cdk:build-subagent` proposes actor-noun names and writes `color`, `model`, and `effort` when you supply them.
- `cdk:rubric-scorer` waives a deduction whose fix would not change how a reader acts on the file, and the README rubric no longer has the Markdown linter check (F3).

### Removed

- Remove the `cdk:rubric-improver` subagent; the skills that used it now go through `/cdk:implement-spec`, so any prompt that names it no longer works.
- Remove the `cdk:task-worker` subagent, a read-only investigator that no skill called; any prompt that names it no longer works.

## [0.8.14] - 2026-11-04

### Added

- `/cdk:audit-code-security` audits a whole repo for exploitable security flaws, verifies each candidate, reports the results, and fixes confirmed ones through `/cdk:implement-spec`.
- `/cdk:audit-code-security` takes `--profile` (`quick`, `standard`, or `deep`), `--range <a>..<b>` (`<b>` must resolve to `HEAD`), and path arguments to narrow the audit; paths left out are counted under `Open:` and listed under `Not hunted:`.
- `/cdk:audit-code-security` keeps its run files under `.cdk-security-audit/` and stops when that directory is not ignored by git.
- `/cdk:audit-code-security` asks once before fixing, with `Fix now` or `Report only`, because fixing runs the project's own checks; `--yes` takes `Report only` and lists the skipped fix under `Open:`.
- `/cdk:audit-code-security` never reads tracked secret-named files or symlinks that point outside the repo or at one, and lists them under `Not hunted:`.
- `cdk:security-reviewer` is a read-only subagent that maps trust boundaries and sinks, hunts one unit, or verifies one candidate for `/cdk:audit-code-security`.
- `/cdk:review-code-changes` accepts intent text and reads commit messages, runs an `intent` review of the changes against them when either exists, skips it with a note under `Open:` when neither does, and may ask permission to read commit messages (a declined read counts as no commits).

### Changed

- `/cdk:audit-subagent` scores low or medium effort as a fit for search, summarize, and lint tasks (rubric C5.1).
- `/cdk:build-subagent` effort guidance favors a lower level when a downstream gate catches a miss, and its effort table describes each level in more detail.
- `cdk:code-reviewer` and `cdk:implementation-planner` run at `high` effort, `cdk:format-lint-analyzer` and `cdk:repo-analyzer` at `medium`, and `cdk:codebase-explorer` uses the `haiku` model.

## [0.8.13] - 2026-11-03

### Changed

- `/cdk:update-rules` writes a Workflow line in the principles rule: state assumptions and ask when the request is unclear, show the possible readings, name a simpler way and push back, and plan multi-step work with a check per step. The rules score (E1) now requires a Workflow line, so existing rules without one score lower until updated.
- `/cdk:update-rules` adds change-scope lines to the `CLAUDE.md` Changes section: every changed line traces to the request, and unrelated dead code outside the edited lines is mentioned, never deleted, while dead code inside edited lines or left unused by the change may be removed.
- `/cdk:update-rules` generates Simplicity, Behavior, and Testing lines that also cover unrequested configurability, impossible internal states, failing-test-first bug fixes, and keeping tests passing through a refactor, and the Behavior line adds following existing style. Its "Guidance, not law" line adds caution over speed, with trivial tasks allowed to skip the Workflow steps.

## [0.8.12] - 2026-11-03

### Added

- `/cdk:address-github-pull-request-review` can read a failing check's log with `gh run view`.
- `/cdk:address-gitlab-merge-request-review` reads the merge request's changed files through `glab` (`glab-get.mjs` `/diffs`), because the GitLab MCP server has no tool for them. It needs GitLab 15.7 or later (the MR `/diffs` API) and stops with a clear reason on an older server.

### Changed

- `/cdk:address-github-pull-request-review` and `/cdk:address-gitlab-merge-request-review` plan their fixes through `cdk:implementation-planner` and apply them through `cdk:plan-implementer` when there are more than 3 fixable items or more than 3 files, as `/cdk:review-code-changes` does; smaller changes are planned and applied inline.
- `/cdk:address-github-pull-request-review` and `/cdk:address-gitlab-merge-request-review` run reply-only items (invalid, already fixed, needs clarification) without a plan, so only fixable items reach the planner.
- `/cdk:address-github-pull-request-review` and `/cdk:address-gitlab-merge-request-review` document each step's sub-steps and state that a push or reply is never pre-approved, so your permission settings decide whether each one asks first.
- `/cdk:address-github-pull-request-review` and `/cdk:address-gitlab-merge-request-review` fetch the changed files only when a fixable item exists, cite each fix's commit as it is after the rebase and push, and stop without committing when the implementer deletes an unplanned file or turns it binary or when the branch name is unsafe to pass to git.
- `/cdk:address-github-pull-request-review` and `/cdk:address-gitlab-merge-request-review` give the regression reviewer the plain `git diff` of the uncommitted fixes, so no base ref is needed.

## [0.8.11] - 2026-11-02

### Added

- `/cdk:review-code-changes` reviews uncommitted and branch changes, fixes each finding, and re-reviews until clean; it never commits or pushes.
- `cdk:code-reviewer` is a read-only subagent that reviews one area of a diff: intent, correctness, security, quality, a sweep for misses, or review threads.

### Changed

- `/cdk:review-github-pull-request` and `/cdk:review-gitlab-merge-request` now spawn `cdk:code-reviewer` instead of `cdk:task-worker` for their reviews and thread checks.
- `/cdk:address-github-pull-request-review` and `/cdk:address-gitlab-merge-request-review` report `needs-clarification` items instead of `unclear` ones, and print an example Output.
- `/cdk:address-github-pull-request-review` and `/cdk:address-gitlab-merge-request-review` spawn `cdk:code-reviewer` to check their fixes for regressions before they commit.
- `/cdk:address-github-pull-request-review` checks the pushed head and the reply count at the end and stops on a mismatch.
- `/cdk:address-github-pull-request-review` stops instead of asking when its input is malformed under `--yes`.
- `/cdk:address-gitlab-merge-request-review` posts review-body replies as one MR summary note and can look up project members and the current user.
- `/cdk:audit-skill` and `/cdk:audit-subagent` track every reported item in a ledger, check the scorer's file coverage, and finish only when each item is fixed or declined.
- `/cdk:audit-skill` and `/cdk:audit-subagent` print an `Items:` line with the reported, fixed, declined, and open counts.
- `/cdk:build-skill` asks which planned approach to use, and takes the recommended one under `--yes`.
- `cdk:rubric-scorer` now runs on the `opus` model.

### Removed

- Remove the `--owned` option from `/cdk:audit-skill` and `/cdk:audit-subagent`; both now edit a target that has uncommitted changes.
- `/cdk:build-skill` and `/cdk:build-subagent` no longer stop on a target with uncommitted changes.

## [0.8.10] - 2026-11-02

### Added

- `/cdk:audit-skill` audits, scores, and fixes one or more skills against a 100-point rubric until no open item is left.
- `/cdk:audit-subagent` audits, scores, and fixes one or more subagents against a 100-point rubric the same way.
- Both audit skills take `--owned` and `--yes`; they score but never edit a target with uncommitted changes.

### Changed

- `/cdk:build-skill` and `/cdk:build-subagent` now plan with `cdk:implementation-planner`, apply the plan inline or with `cdk:plan-implementer`, then run `/cdk:audit-skill` or `/cdk:audit-subagent`.
- `/cdk:build-skill` and `/cdk:build-subagent` report an `Audit:` line instead of the old `Score:` and `Rounds:` lines.
- `/cdk:build-skill` `improve` mode now runs the validator first as its baseline and reports `Baseline: validate-skill pass | fail`.
- The subagent validator requires `color: cyan` on read-only subagents and `color: red` on subagents that can write.
- `cdk:rubric-scorer` accepts the new `skill-audit` and `subagent-audit` kinds, and the bundled subagents have clearer descriptions and examples.

## [0.8.9] - 2026-11-01

### Changed

- Skills no longer enter plan mode or wait for a confirmation; each prints its plan or summary and proceeds.
- `/cdk:push-commits`, `/cdk:push-tags`, and `/cdk:create-git-tag` print what they will do and then run, with no Yes or Stop question.
- `/cdk:commit-changes` prints its commit groups and then commits, with no approval step.
- `/cdk:review-github-pull-request` and `/cdk:review-gitlab-merge-request` print the verdict and then post the review without asking first.
- `/cdk:create-github-release` creates or edits the release without a plan approval step.
- `/cdk:merge-github-pull-request` and `/cdk:merge-gitlab-merge-request` ask only for the method and branch cleanup, then merge, and report a refused merge with the host's exact error.
- Both merge skills still stop, without asking, on a closed, merged, draft, or conflicting change and when the head moved since it was read; they never merge a different head.
- `/cdk:merge-github-pull-request` uses admin bypass only when your input asks for it and you own the PR, and reports the blockers otherwise; `/cdk:merge-gitlab-merge-request` never bypasses protection.
- `/cdk:switch-branch` asks only whether to push and no longer offers a Stop option.
- `/cdk:delete-branches` never force-deletes; a branch that is not fully merged is reported as `Local skipped: <branch@sha> not fully merged`.
- `/cdk:rebase-onto` pushes a rebased branch only with a pinned `--force-with-lease` when the upstream is `origin/<branch>`, and otherwise stops without pushing.
- `/cdk:push-commits` stops on an unsigned commit; `/cdk:create-github-issue` and `/cdk:create-gitlab-issue` stop on a closed issue unless your input names it; `/cdk:upgrade-dependencies` stops on a dirty tree.
- `setup-*` skills never overwrite a file they did not create, rotate a token, or delete a `.gitignore` line; `/cdk:setup-husky` stops on another hook owner or a custom `core.hooksPath`. Each lists what it left under `Open:`.
- `/cdk:fix-spec-kit-bug` re-runs only local checks, and `/cdk:implement-spec` lists unplanned paths under `Open:` instead of reverting them.
- `/cdk:delete-branches --yes` selects no branch and reports that a person must choose.
- `--yes` runs unattended for every skill: no questions, recommended options taken, assumptions listed under `Open:`.
- Skill reports no longer include `Plan mode:` or `Confirmed:` lines, and `Result: cancelled` is gone from skills that no longer ask to confirm.

### Removed

- The `--no-plan` flag is removed from every skill that had it; pass `--yes` for an unattended run, or none to answer questions.

### Security

- Development dependency `minimatch` is pinned to 11.0.3 to clear a denial-of-service advisory; the audit allowlist for it is removed.

## [0.8.8] - 2026-10-31

### Added

- `/cdk:setup-dotnet-api` sets up a .NET Clean Architecture Web API on the latest stable SDK with EF Core, Scalar, ULID, Serilog, FluentValidation, tests, and JSON:API.
- `/cdk:setup-laravel-api` sets up a Laravel API at the latest stable versions with data stores, Scalar docs, Pint, Pest, Boost, IDE Helper, ULID migrations, and JSON:API.
- `/cdk:setup-nextjs-app` sets up a Next.js app at the latest stable versions with Tailwind CSS, Vitest, Playwright, Orval, Zod, MSW, and Faker at 80% coverage.
- `/cdk:update-dependabot` creates or updates `.github/dependabot.yaml` from the repo's package ecosystems and directories, merged in place and checked against the schema.
- `/cdk:update-statusline` creates or updates the user-scoped Claude Code status line, giving the git branch name a distinct bold color.
- `/cdk:update-rules` offers each instruction repeated twice or more as a rule, and three or more times also as a skill to build, or lets you omit it.

### Changed

- `/cdk:build-skill` and `/cdk:build-subagent` apply rubric fixes through the `cdk:rubric-improver` subagent, falling back to inline edits when it is unavailable.
- `cdk:rubric-scorer` gives each deduction an exact fix at `file:line` with its source, using web search or fetch for official docs, or marks it unverified.
- `cdk:rubric-improver` re-reads the cited evidence before each edit, lists fixes it cannot confirm under `Blocked:`, and needs the spawning skill path only when the user names one.
- `/cdk:setup-linters` writes yamllint `quoted-strings` as only-when-needed and reports needlessly quoted strings under `Open:` without auto-fixing them.
- `/cdk:setup-formatters` sets yamlfmt `force_quote_style` to match an existing yamllint `quote-type` of `single` or `double`.
- `/cdk:setup-formatters --no-plan` asks one Go or Stop gate naming each install and write before making them.

## [0.8.7] - 2026-10-31

### Added

- The read-only `implementation-planner` subagent.

### Changed

- `/cdk:implement-spec` plans through `cdk:implementation-planner` and re-plans when a goal stays unmet.
- Skills invoke and spawn by their `cdk:` name first, with a plain-words fallback, and never spawn `Explore` or `general-purpose`.
- `/cdk:build-skill` writes name-first calls and spawns, and deducts when plain words alone replace a matching component.

## [0.8.6] - 2026-10-31

### Added

- `/cdk:build-docker-compose` asks whether the app is a Backend API or Frontend UI, and which existing Dockerfile to build from, or suggests `/cdk:build-dockerfile`.
- For a Backend API, `/cdk:build-docker-compose` offers SQL, NoSQL, search, cache, messaging, SMTP testing, and object storage services, each with a healthcheck the app waits on.
- For a Swarm stack, `/cdk:build-docker-compose` asks each service's mode, placement, replicas, resources, and restart, rollback, and update policy, and omits documented defaults.

### Changed

- `/cdk:build-docker-compose` asks for a Compose / DevContainer or Compose Deploy target and reports `Target:` and `App:` lines; `Mode:` no longer names plain Compose or Swarm.
- `/cdk:build-docker-compose --yes` takes each recommended answer and lists it under `Open:` instead of leaving every choice unset.
- `/cdk:address-github-pull-request-review` and `/cdk:address-gitlab-merge-request-review` also handle outdated threads and review-body findings in any review state, answered in one summary comment.
- Both address skills fix suggestions and nits too, fixing the root cause and its sibling occurrences, then re-read the full diff for regressions.
- Both address skills reply to invalid items with evidence and to unclear items with one question, and still never resolve a thread.
- `/cdk:address-gitlab-merge-request-review` fixes a note only when its author is a project member with Developer access or higher, and `/cdk:address-github-pull-request-review` applies the same rule to non-collaborators; other authors get a clarifying question.
- Both address skills skip an item already answered by the authenticated user, including their earlier summary comment.
- `/cdk:build-docker-compose` asks each Clarify group across as many calls as needed, at most 4 questions per call.
- Both address skills commit through `/cdk:commit-changes` and end with a `Ledger:` line that accounts for every item.
- `/cdk:review-github-pull-request` and `/cdk:review-gitlab-merge-request` always review the full diff; open threads still force `REQUEST_CHANGES`.
- Both review skills split large diffs into up to 4 batches, let reviewers read callers and tests, sweep for missed findings, and report a `Coverage:` line.
- `/cdk:review-gitlab-merge-request` reports a `Plan mode:` line.
- `/cdk:commit-changes` runs `/cdk:switch-branch` to leave a protected branch instead of creating the branch itself.
- `/cdk:switch-branch` uses a given branch name or description directly, and reads the changes only when the input leaves the branch type open.
- Only `/cdk:switch-branch` switches branches and only `/cdk:commit-changes` commits, apart from named exceptions; `/cdk:build-skill` checks new skills against this rule.

## [0.8.5] - 2026-10-29

### Added

- `/cdk:create-github-issue` creates a GitHub issue from the repo's issue template, or updates one by URL or number, filling every field and setting existing labels.
- `/cdk:create-gitlab-issue` creates a GitLab issue from the project's issue template, or updates one by URL or IID, filling every field and setting existing labels.

## [0.8.4] - 2026-10-28

### Added

- Every plugin task skill accepts `--yes` to run unattended, taking recommended options and listing assumptions under `Open:`; destructive steps are still asked or skipped.
- Skills with a plan mode accept `--no-plan`, which skips plan mode but still asks every question.

### Changed

- Skills may invoke other skills, preferring a plain "run the <name> skill" line, and spawns may name the matching `cdk` subagent as a fallback.
- `/cdk:build-skill` validation no longer flags Skill tool use, `run /x` lines, or named plugin agents, and still rejects `${CLAUDE_PLUGIN_ROOT}` paths and `Next:` skill commands.
- `/cdk:build-skill` gives new task skills `--yes` and `--no-plan` flags and a `Plan mode:` output line, and scores them against these rules.
- `/cdk:build-subagent` always rescores after each fix round before deciding whether to stop.

## [0.8.3] - 2026-10-28

### Changed

- The README status line shows the current version (it said v0.8.1).

## [0.8.2] - 2026-10-28

### Added

- `/cdk:delete-branches` deletes local, remote, or both git branches you pick from paged lists, never the default, host-protected, current, or worktree branches, and confirms its plan before deleting anything.

## [0.8.1] - 2026-10-27

### Added

- Pushing a version tag (`vX.Y.Z`) publishes the GitHub release from that version's `CHANGELOG.md` section, as a prerelease when the tag has a `-` suffix.
- Pull requests to `main` run a Lint workflow that checks `npm run lint` on GitHub Actions.

## [0.8.0] - 2026-10-27

### Added

- `/cdk:build-github-workflow` creates or updates GitHub Actions workflow files in `.github/workflows` (CI, release, deploy, scheduled, PR automation) with exact-tag pins, and validates them with a bundled checker.
- `/cdk:build-github-action` creates or updates a custom GitHub Action (composite, JavaScript, or Docker) with `action.yml`, a test workflow, and a README, and validates it with a bundled checker.
- `/cdk:build-gitlab-ci` creates or updates a GitLab CI/CD pipeline as a thin `.gitlab-ci.yml` plus one file per job in `.gitlab/ci`, with exact image tags, validated through CI Lint.
- `/cdk:draft-prompt` asks where your project rules live, with a "None" option, and names the confirmed files in the drafted prompt instead of assuming `CLAUDE.md`.

### Changed

- `/cdk:draft-prompt` researches the repo before asking each open field, and allows up to 3 clarify rounds of 4 questions each; it adds a `Rules:` line to its output.

### Removed

- `/cdk:build-github-workflows` is removed (breaking); use `/cdk:build-github-workflow` for workflows or `/cdk:build-github-action` for reusable actions.

## [0.7.0] - 2026-10-27

### Added

- `/cdk:open-gitlab-merge-request` creates a GitLab merge request from the diff, or updates one by IID, URL, or branch, with a Conventional Commits title and the project's template.
- `/cdk:review-gitlab-merge-request` reviews one GitLab merge request, replies to and resolves addressed threads, and approves when no blocking issue is left.
- `/cdk:address-gitlab-merge-request-review` fixes open discussions, change requests, and failing pipelines on a GitLab merge request, then commits, pushes, and replies.
- `/cdk:merge-gitlab-merge-request` squash-merges one GitLab merge request when it is approved and its pipeline is green, and never bypasses protection.
- `/cdk:create-git-tag` creates a local annotated tag at HEAD from the newest dated `CHANGELOG.md` version, without pushing it.
- `/cdk:push-tags` pushes local tags missing on the remote by name after you confirm, and reports tags that differ between local and remote.

### Changed

- `/cdk:create-github-release` takes a tag, release URL, or release ID instead of `--prefix` and `--yes`, and writes only after you approve its plan.
- `/cdk:create-github-release` asks weighted tag and draft-or-publish questions, and creates a missing tag on GitHub from the default branch instead of tagging locally.
- `/cdk:create-github-release` updates an existing release, merging the `CHANGELOG.md` section into its notes and setting its draft or pre-release state.

### Removed

- `/cdk:publish-tag` is removed; use `/cdk:create-git-tag`, then `/cdk:push-tags`.
- `/cdk:publish-github-release` is removed; use `/cdk:create-github-release`, which now creates drafts and publishes or updates releases.

## [0.6.0] - 2026-10-27

### Added

- `/cdk:build-hook` creates or updates a Claude Code hook at plugin, project, or user scope from the live hooks reference, and writes only after you approve the plan.
- `/cdk:interrogate-requirements` questions a rough requirement, task, or spec until every requirement is unambiguous, then outputs a spec with a decisions and assumptions log.
- `/cdk:setup-formatters` sets up one formatter per repo file type at a verified version, with its config and ignore paths, after you approve the plan.
- `/cdk:setup-linters` sets up linters per repo file type at verified versions, disabling only the rules that a present formatter's docs list.
- Decision questions show a weighted score table with cited sources and recommend the highest total; a close call (top two within 5 points) recommends nothing.
- `/cdk:build-skill` asks a scored complexity question in create mode; a non-simple skill it builds enters plan mode first, and a simple one confirms before its first write.

### Changed

- Claude can invoke most skills from a plain request without the slash command; the Spec Kit skills and the `/cdk:setup-*` skills still need the slash command.
- Every fix or retry round re-enters plan mode for its own approval; a declined or unattended round applies nothing, except in `/cdk:implement-spec --yes` and unattended `/cdk:update-readme` runs.
- `/cdk:assess-spec-kit-idea`, `/cdk:commit-changes`, `/cdk:fix-spec-kit-bug`, `/cdk:open-github-pull-request`, `/cdk:rebase-onto`, `/cdk:review-github-pull-request`, `/cdk:run-spec-kit`, `/cdk:setup-git`, and `/cdk:setup-spec-kit` enter plan mode first.
- Plan approval replaces the separate confirmations in `/cdk:assess-spec-kit-idea`, `/cdk:commit-changes`, `/cdk:fix-spec-kit-bug`, `/cdk:run-spec-kit`, `/cdk:setup-git`, and `/cdk:setup-spec-kit`.
- Unattended `/cdk:fix-spec-kit-bug` and `/cdk:run-spec-kit` runs no longer apply fixes or edits; they list them under `Open:`.
- `/cdk:update-editorconfig`, `/cdk:update-gitignore`, and `/cdk:update-readme` ask Yes or No before writing instead of entering plan mode.
- `/cdk:publish-github-release` asks Yes or No before creating a new draft release.
- `/cdk:publish-tag`, `/cdk:publish-github-release`, and `/cdk:create-github-release` stop an unattended run unless you pass `--yes`; nothing is tagged, pushed, or published.
- `/cdk:review-github-pull-request` requests changes on the threads alone while any thread is open, and runs the full diff review once every thread is settled.
- `/cdk:review-github-pull-request` replies to every thread it judged, including unaddressed ones and ones only their opener can resolve, before submitting the review.
- `/cdk:review-github-pull-request` approves with kept suggestions, nitpicks, and unverified items posted as non-blocking, instead of downgrading to a comment.
- `/cdk:update-readme` finds `README.*` in the root, `.github/`, `.gitlab/`, or `docs/`, detects the host, and edits the file where it is.
- `/cdk:update-readme` detects one of 9 project types and asks a weighted template question; its argument is now `[type | score]`.
- `/cdk:update-readme` asks for a maximum length when a README would run past 200 lines, and splits an oversized README into linked files without deleting content.
- `/cdk:update-readme` writes portable Markdown, converting GitHub alerts and table-of-contents markers, and leaves a `TODO` note for each command or fact it cannot verify.
- `/cdk:upgrade-dependencies` and `/cdk:address-github-pull-request-review` revert an item's edits when its fix round is declined or unattended.
- `/cdk:commit-changes` drops the Regroup option; reject the plan with grouping hints to regroup, up to 3 times.
- `/cdk:commit-changes`, `/cdk:setup-git`, `/cdk:fix-spec-kit-bug`, and `/cdk:run-spec-kit` report a `Plan mode:` line in their output.
- `/cdk:setup-git` always runs the signing smoke test after you approve the plan; it can no longer be skipped.
- `/cdk:setup-spec-kit` reinstalls an extension with missing skill directories as part of the approved plan instead of asking.
- `/cdk:run-spec-kit` no longer asks whether to continue when the working tree has uncommitted changes.
- `/cdk:update-readme` asks to create a README at the root when none is found.
- `/cdk:update-readme` checks line counts and relative links after writing and reports them in a `Verify:` line.

### Removed

- Remove `/cdk:setup-format-lint`; use `/cdk:setup-formatters` and `/cdk:setup-linters` instead, which install nothing in unattended runs.
- Remove the `UserPromptSubmit` hook that asked whether to enter plan mode on each prompt; `#plan` and `#noplan` no longer do anything.

## [0.5.0] - 2026-10-25

### Added

- `/cdk:merge-github-pull-request` merges one GitHub pull request through the GitHub MCP server, with `gh` only where MCP lacks a step. It asks the merge method (squash recommended) and whether to delete the branch before merging, then verifies the merge commit. An admin bypass is offered only for your own PRs, with `ADMIN` permission, after you confirm.
- `/cdk:review-github-pull-request` reviews one GitHub pull request on its own: it resolves addressed threads, analyzes in parallel, and posts one review pinned to the head SHA after one confirmation.
- `/cdk:push-commits` pushes the current branch's pending commits to its origin branch with one normal push after you confirm (flags unsigned, fixup, and behind-remote commits); it stops with the reason when none are pending, on a protected branch, or on a detached HEAD.
- `/cdk:open-github-pull-request` creates a GitHub pull request from the diff, or updates one by URL or number, with a Conventional Commits title and the repo's filled template. It waits for your confirmation before any create or update.
- `/cdk:address-github-pull-request-review` addresses a GitHub pull request's open review threads, change requests, and failing checks: it triages each item, fixes the valid ones with tests in one commit per item, pushes once, and replies on each addressed thread with the short SHA. It enters plan mode first, and the approved plan covers the push and replies. It never force-pushes or resolves threads, and `--dry-run` prints the push and replies instead of running them.

### Changed

- `/cdk:update-changelog`, `/cdk:update-editorconfig`, and `/cdk:update-gitignore` enter plan mode after their pre-flight check and write only after you approve the plan; `/cdk:update-gitignore` still shows the exact lines it appends.
- `/cdk:build-docker-compose`, `/cdk:build-dockerfile`, `/cdk:build-github-workflows`, `/cdk:build-subagent`, `/cdk:build-skill`, and `/cdk:upgrade-dependencies` enter plan mode after their pre-flight check; you approve the write with the plan.
- `/cdk:commit-changes` asks you to confirm the plan (Commit, Regroup, or Stop) before committing; unattended runs stop and report the plan.
- `/cdk:build-skill` builds standalone skills (no other skill invoked, every subagent spawn has an inline fallback), asks a weighted invocation question every run with a score preview per option, and scores the result with a read-only scorer subagent against a 100-point rubric, fixing inline until 100/100 or a stall (at most 10 rounds). Each fix round enters plan mode for approval before editing, and it always rescores afterward.
- `cdk:rubric-scorer` reads the `/cdk:build-skill` rules reference and rubric for a skill, takes the invocation choice as input, and reports the pass mark from the rubric.
- Rename `/cdk:scan-sonarqube` to `/cdk:setup-local-sonarqube`, which is setup-only; the old name no longer works. It writes `compose.sonar.yaml` (pinned SonarQube Community Build; for a supported stack, a `scan`-profile scanner service that waits for the server's healthcheck and reads `.env.sonar`) and merges `sonar: start`, `sonar: stop`, and `sonar: scan` tasks into `.vscode/tasks.json`. The scan, fix, and teardown loop is gone; an unsupported stack gets a server-only file and a researched approach. An existing file is never overwritten without your choice.
- `/cdk:setup-local-sonarqube` also configures the server: it starts it only when needed, sets the admin password, creates the project, rotates an analysis token, writes `SONAR_HOST_URL`, `SONAR_TOKEN`, and `SONAR_ADMIN_PASSWORD` to `.env.sonar` (mode 600, added to `.gitignore`), and stops the server again. `sonar: scan` no longer prompts for a token; `sonar: start` waits until the server is healthy. Maven and Gradle scans use `./mvnw` or `./gradlew` when the wrapper is tracked, the CLI scanner scans the repo in place, and image tags come from Docker Hub's documented tags endpoint (the highest of all listed tags).
- `cdk:version-resolver` accepts `pin: sha | tag` and finds a project's lockfile or manifest with Glob.
- `/cdk:implement-goal` is renamed `/cdk:implement-spec`, with the title "Implement Spec" and a description that now says "implement a spec". Use the new name; the old one no longer exists.
- `cdk:plan-implementer` drops the unused `review-group` kind and its `kind` input; `/cdk:implement-spec` now reports its unmet self-check criteria.
- `cdk:format-lint-analyzer`'s description now says when to delegate.
- The `cdk:plan-implementer`, `cdk:version-resolver`, `cdk:change-analyzer`, and `cdk:rubric-improver` descriptions now name when to delegate.
- `cdk:version-resolver` no longer returns the unused `Stack` line for dependencies.
- `cdk:change-verifier` now runs on opus.
- `cdk:change-analyzer` and `cdk:conflict-analyzer` no longer have Glob.
- The `cdk:rubric-scorer`, `cdk:practices-reviewer`, and `cdk:rubric-improver` descriptions now say when to delegate.
- `/cdk:build-github-workflows` asks whether to pin actions by commit SHA when the repo or org requires it.
- `/cdk:commit-changes` no longer pushes; it only commits, and the push is a separate step.
- `/cdk:setup-devcontainer` and `/cdk:assess-spec-kit-idea` now print `Next:` or `Open:` hints instead of chaining another skill.
- Every skill except `/cdk:draft-prompt` is explicit-only (`disable-model-invocation: true`), so no skill invokes another.
- Dead `Next:` hints and "chained by" notes are removed from the remaining skills.
- `/cdk:build-skill` is self-contained and runs only when you invoke it: it spawns only a read-only investigator subagent, for audits of many skills, and no longer uses the 100-point rubric, or `skill-creator`, and it names no other skill. It gains a fit gate (skill, subagent, `context: fork`, or not a skill), one `references/rules.md`, an `assets/SKILL.template.md`, and routing evals.
- `/cdk:build-dockerfile` and `/cdk:build-docker-compose` resolve Docker Hub tags through the new `images` kind of `cdk:version-resolver`.
- `/cdk:build-subagent` scores with a read-only scorer subagent, and its score loop stops at 100 instead of 95.
- `/cdk:build-skill` flags plugin-qualified agent names in a skill, and allows command injection only in `SKILL.md` with an `||` fallback.
- The skill checker is renamed `validate-skill.mjs`, drops `--allow`, and also flags first or second person descriptions, nested references, reserved folders, parent or absolute paths, unmarked Claude Code-only keys, `agent` without `context: fork`, `context: fork` without `background`, side-effect tools without `disable-model-invocation`, and time-sensitive text.
- `/cdk:build-docker-compose` review mode now picks the plain or Swarm checks without asking and never fixes the file or runs `dclint-fix`; renaming `docker-compose.yml` is a named `compose-rename` command, and `node --version`, `npm view dclint version`, and `git mv` are pre-approved.
- `/cdk:build-dockerfile` prints a `Purpose:` line and defines the throwaway test tag; `/cdk:build-dockerfile` and `/cdk:build-github-workflows` no longer allow spawning `cdk:plan-implementer`, and the workflows skill drops the undeclared `--auto` and `--yes` flags.
- `/cdk:assess-spec-kit-idea` separates "no AskUserQuestion but a user can reply" from "no one can answer" and drops the never-emitted `nothing-to-do` result.
- `/cdk:build-subagent` runs its delegation test through a named `delegation-test` command, with `claude --print` pre-approved.
- `/cdk:build-subagent` accepts the `Question:` contract for a missing input and single-domain agents with a `kind` switch.
- `cdk:task-worker` has a narrower description: multi-step read-only investigations that no `cdk:codebase-explorer` kind covers.
- Ten agents no longer invite auto-delegation: `cdk:change-analyzer`, `cdk:conflict-analyzer`, `cdk:format-lint-analyzer`, `cdk:plan-implementer`, `cdk:practices-reviewer`, `cdk:repo-analyzer`, `cdk:rubric-improver`, `cdk:rubric-scorer`, `cdk:speckit-open-items-analyzer`, and `cdk:version-resolver`. They run when a skill or you name them.
- `cdk:change-analyzer` returns `Question:` for missing input instead of `Questions:`.
- `/cdk:draft-prompt` drafts a prompt with Context, Task, Constraints, Done when, and Guardrails sections, turns a bug report into a read-only investigation first, and no longer spawns a subagent.
- `/cdk:build-subagent` writes nothing until you confirm its brief, backs up an agent file before editing it, and stops when the target is not a subagent unless you choose to build anyway.
- `/cdk:build-github-workflows` and `/cdk:build-docker-compose` print the files and ask once before writing them.
- `/cdk:setup-git` confirms before initializing a repo, turning on signing by default, and writing `.gitignore`.
- `/cdk:setup-format-lint` enters plan mode and installs tools and writes configs only after you approve the plan.
- `/cdk:implement-spec`, `/cdk:setup-devcontainer`, `/cdk:setup-graphify`, `/cdk:setup-husky`, `/cdk:setup-local-sonarqube`, `/cdk:update-readme`, and `/cdk:update-rules` enter plan mode; nothing is installed or written before you approve the plan.
- `/cdk:assess-spec-kit-idea` asks `Run assessment` before it writes anything.
- `/cdk:build-skill` and `/cdk:build-subagent` ask a weighted name question when creating, and when updating only if the name breaks a rule or you ask to rename.
- `/cdk:create-github-release` creates the tag only when it does not exist locally and pushes it only when the remote lacks it.
- `/cdk:rebase-onto` asks for permission before aborting a rebase; `git rebase --abort` is no longer pre-approved.
- `/cdk:update-changelog`, `/cdk:update-editorconfig`, `/cdk:update-gitignore`, `/cdk:update-readme`, `/cdk:update-rules`, `/cdk:build-docker-compose`, `/cdk:build-dockerfile`, `/cdk:build-github-workflows`, and `/cdk:upgrade-dependencies` fall back to doing the work inline when a subagent is unavailable, and stop with a named `Result:` and `Stopped:` when `Write` is unavailable, a scorer return is malformed, or a verify cap is hit.
- `/cdk:upgrade-dependencies` no longer asks about each major twice in plan mode (the plan edit replaces the question), and its step 11 retries only reverted packages.
- `/cdk:build-skill` handles a declined or rejected plan: it asks Apply, Skip item, or Stop when plan mode was declined, revises and re-submits up to three times when the plan is rejected, and stops with `cannot interact` when nobody can answer.
- `/cdk:build-subagent` no longer writes the docs snapshot before you approve the plan, and asks once before a score-loop edit outside the Brief.
- `/cdk:build-docker-compose`, `/cdk:build-dockerfile`, and `/cdk:build-github-workflows` print the plan and ask you to leave plan mode when `ExitPlanMode` is unavailable.
- `/cdk:build-docker-compose` recommends log rotation and `x-` anchors; `/cdk:build-dockerfile` recommends `RUN --network=none` and SBOM and provenance build flags; `/cdk:build-github-workflows` recommends `actions/attest-build-provenance` and Dependabot `groups`.
- `/cdk:update-changelog` runs on all history or the last 50 commits with a defined commit range, and `/cdk:update-rules` deletes a tracked file with `git rm` after you answer Delete.
- `/cdk:build-skill` scores an improve run before plan mode and stops with `nothing-to-do` at 100/100, and it writes evals to the target skill's `references/evals.md`.
- `/cdk:build-subagent` lists fields above your Claude Code version under `Unverified` and skips `validate-agents` below v2.1.233.

### Removed

- The unused `cr-summary` mode of `cdk:change-analyzer`.
- Skills `/cdk:bump-version`, `/cdk:prepare-change-request`, `/cdk:review-change-request`, `/cdk:review-local-changes`, `/cdk:address-change-request-review`, `/cdk:ship-release`, `/cdk:setup-permissions`, `/cdk:debug-issue`, `/cdk:setup-testing`, `/cdk:scan-vulnerabilities`, `/cdk:add-unit-tests`, `/cdk:add-integration-tests`, `/cdk:add-e2e-tests`, `/cdk:setup-project`, and the project skill `prepare-release`.
- Agents `cdk:cr-reviewer`, `cdk:cr-feedback-analyzer`, and `cdk:security-scanner`, and the `tests` kind of `cdk:repo-analyzer`.
- The release gate in the pull request skills; the `release-check` CI job, `scripts/release-check.mjs`, and `.claude/release-policy.json`.

### Fixed

- `/cdk:build-dockerfile` skips its throwaway test build only when the error says it cannot connect to the Docker daemon; other build failures are findings.
- `/cdk:update-rules` names the path in its undo command for a deleted file.

## [0.4.1] - 2026-10-24

### Changed

- Skills that spawn subagents now give each one a complete brief, and a subagent with missing or ambiguous input returns `Question:` instead of guessing.
- Skills call the GitHub and GitLab MCP tools before the `gh` and `glab` commands, and fall back to the commands when the server is unavailable.
- `cdk:version-resolver` looks up GitHub releases and tags through MCP first, then falls back to `gh api`.
- `/cdk:review-change-request` resolves any open thread, whatever its author, once a later commit fixes it, the explanation is accepted, or the code is gone, and replies to it (own threads only under `--yes`). Its `Threads resolved` line splits fixed, accepted, and obsolete and counts others' threads, and a thread that still needs addressing requests changes and blocks the merge.
- `/cdk:address-change-request-review` posts each fix reply right after the push, as a short "Fixed in <sha>" note, and asks only about the other replies.
- `/cdk:update-changelog` enforces the strict Keep a Changelog format: exact header, SemVer line, link references, and no bold prefixes.

## [0.4.0] - 2026-10-24

### Added

- `/cdk:build-docker-compose` writes, improves, or reviews a Docker Compose file for plain Compose or a Swarm stack: `compose.yaml` or `compose.<scope>.yaml`, long syntax, exact-tag images found on Docker Hub, no secret values. It validates with `docker compose config` or `docker stack config` and lints with `dclint`, and never starts containers.
- `/cdk:scan-sonarqube [max-iterations=<n>] [--yes]` sets up SonarQube Community Build and its scanner in Docker, scans the repo (Maven, Gradle, or the CLI scanner), fixes issues through `cdk:plan-implementer` and `cdk:change-verifier`, and rescans until clean (default 3 iterations, range 1–5). The repo is mounted read-only, no `NOSONAR` suppressions are added, nothing is committed, and the container, network, and volumes are removed at the end.

### Changed

- `/cdk:setup-editorconfig` is renamed `/cdk:update-editorconfig`. Use the new name; the old one no longer exists. It now writes only the properties that differ from `[*]` per file type, groups types with identical properties, removes a stale section and its comment, and reports removals on a new `Removed:` line.
- `/cdk:update-project-instructions` is renamed `/cdk:update-rules`. Use the new name; the old one no longer exists. Arguments and output are unchanged.
- `/cdk:build-dockerfile` pins base images by exact tag only (no digests), requires a default on every `ARG`, researches the vendor's official install method, and test-builds the default target to a throwaway tag to compare the image's user and exposed ports with the plan before removing it. hadolint runs on every Dockerfile when installed.
- `/cdk:build-github-workflows` pins actions by exact `vX.Y.Z` tag only; hash pinning required by a repo or org is reported under `Open:` instead of applied. Steps repeated in two or more jobs move to composite actions under `.github/actions/<name>/`, and `act -n` validates the result when `act` and Docker exist.
- `/cdk:setup-devcontainer` now smoke-tests the config with `devcontainer up` and `devcontainer exec true` (the labelled container is always removed), runs `shellcheck` on `init-firewall.sh`, always sets `workspaceFolder` to `/workspaces/${localWorkspaceFolderBasename}`, and asks which host VS Code extensions to include.
- `/cdk:setup-format-lint` writes only non-default config keys, uses markdownlint-cli2 alone for Markdown (no Prettier), and adds `*.md` and `*.markdown` to `.prettierignore` when Prettier runs beside it.
- `cdk:version-resolver` returns exact tags (`ref | tag | source | note`) with no SHA or digest, `cdk:repo-analyzer` reports a required SHA-pinning policy as a warning only, and `cdk:practices-reviewer` flags an `ARG` without a default and also checks composite actions.
- Skill rubric B3 now exempts cited facts and `Required` items, and each deduction must quote the `file:line` it names, so rescoring a skill no longer picks a new target each time.

### Fixed

- The plan-mode prompt hook now also gates namespaced plugin skills such as `/cdk:build-skill`; built-in slash commands (`/compact`) and `!` shell prompts are still skipped.

## [0.3.0] - 2026-10-23

### Added

- `/cdk:update-gitignore` explores the repo, through `cdk:repo-analyzer` (kind `gitignore`), for generated, local, and secret paths that should not be committed, reports each with its evidence and confidence, and appends the ones you approve to the root `.gitignore`. It skips paths already ignored, never reads `.env*` contents, and never untracks, commits, or pushes; tracked files that match are only reported.
- `/cdk:publish-github-release` publishes a draft GitHub release: it finds the drafts (several → you pick one, or `--tag <tag>` names it) or drafts a new one from the latest `CHANGELOG.md` section (the `--tag` version's section with `--tag`), then asks the action (publish or keep as draft), latest or pre-release, whether to replace the draft's notes with the changelog section, an optional discussion category, and, for an Action repo, whether to list it on the GitHub Marketplace (a web-only step, so on Yes it keeps the release a draft and hands you its link to publish from the browser). The tag must already exist on `origin`; the skill never creates a tag, never edits a published release, and never forces (`--yes` publishes the lone draft with the defaults).
- `/cdk:setup-format-lint` covers TOML (Taplo), GitHub Actions workflows (actionlint), SQL (SQLFluff), Terraform (`terraform fmt`, TFLint), Rust (rustfmt, Clippy), Ruby (RuboCop), Java (google-java-format, Checkstyle), Kotlin (ktlint), Swift (SwiftFormat, SwiftLint), Vue and Svelte (Prettier, ESLint plugins), C and C++ (clang-format, clang-tidy), Lua (StyLua, Luacheck), Bats files (shfmt, ShellCheck), and mypy as an optional Python linter.

### Changed

- Every subagent now sets `effort` (`low` for `format-lint-analyzer` and `repo-analyzer`, `high` for `change-verifier` and `cr-reviewer`, `xhigh` for `conflict-analyzer`, `medium` for the rest), and `check-agent` warns (A5) when `model` or `effort` is missing. `rubric-scorer` and `rubric-improver` now cover `effort`.
- Subagent hardening: `change-analyzer` never reads `.env*` or key file contents and also reads staged changes; `conflict-analyzer` caps its log read; `security-scanner` guards its `rm -rf` of the raw path; `repo-analyzer` runs its `readme` and `workflows` git commands with `-C <root>`; `conflict-analyzer`, `security-scanner`, and `speckit-open-items-analyzer` document their `Question:` Return line; and `speckit-open-items-analyzer` puts its inputs in Task step 1 and its missing-input step after Self-check.
- Skills no longer spawn the built-in `Explore` or `general-purpose` agents: new read-only `cdk:codebase-explorer` (kinds `locate`, `hypothesis`, `facts`, `leftovers`, `triage`) and `cdk:task-worker` agents with fixed `## Return` blocks replace them, `/cdk:debug-issue`, `/cdk:build-subagent`, `/cdk:implement-goal`, `/cdk:draft-prompt`, `/cdk:upgrade-dependencies`, and `/cdk:scan-vulnerabilities` call the explorer, and every skill's Efficiency line names the cdk agents. `check-skill` warns when a skill body spawns either built-in.
- `/cdk:setup-format-lint` now writes every ignore path that exists to each tool's own ignore config, including `node_modules/`, instead of skipping tools that inherit `.gitignore` or skip a path by default; new configs no longer enable `.gitignore` inheritance.
- `/cdk:setup-format-lint` writes matching yamlfmt and yamllint configs (indent, document start, comment padding, sequence indent, line endings) and turns YAML line length off in both; a kept config that conflicts or sets a line limit is listed under `Open:`.
- `/cdk:implement-requirement` is renamed `/cdk:implement-goal`, with the title "Implement Goal" and a description that now says "implement a goal". Use the new name; the old one no longer exists.
- The role-specific subagents are merged into 15 agents that take a `kind` or `role` input, with no stubs left under the old names. Update any direct use of the old names:
  - `cdk:repo-analyzer` replaces the devcontainer, gitignore, permission, project-instruction, readme, test-gap, and workflow analyzers.
  - `cdk:rubric-scorer` and `cdk:rubric-improver` replace the per-kind (agent, skill, readme, project-instruction) scorers and improvers.
  - `cdk:cr-reviewer` replaces the five `cr-*-reviewer` agents (`correctness`, `tests`, `security`, `maintainability`, `docs`).
  - `cdk:practices-reviewer` replaces the Dockerfile and workflow reviewers.
  - `cdk:version-resolver` replaces `cdk:actions-version-resolver` and `cdk:dependency-analyzer`.
  - `cdk:cr-feedback-analyzer` replaces the feedback collector, planner, and replier.
  - `cdk:plan-implementer` and `cdk:change-verifier` replace the feedback implementer and verifier and the requirement implementer and verifier.
- `/cdk:implement-goal` now implements through `cdk:plan-implementer` and reviews and tests through `cdk:change-verifier` (`goals`); findings and failed checks go back to the implementer as a fix list, then a fresh verifier run, up to the existing fix cap.
- `/cdk:build-agent` is renamed `/cdk:build-subagent`. Use the new name; the old one no longer exists.
- Working-discipline directives (rigor and efficiency) are added to all skills, subagents, and project rules, and to the `build-skill` and `build-subagent` templates and style rules.
- The README title now reads `CDK`.
- `/cdk:commit-changes`, `/cdk:switch-branch`, `/cdk:add-unit-tests`, and `/cdk:setup-spec-kit` ask before a destructive step (unstaging a split, moving or rewriting existing tests, a `--force` init in a non-empty project); unattended runs keep the old behavior or skip the step and report it under `Open:`.
- `/cdk:review-local-changes`, `/cdk:update-changelog`, `/cdk:build-dockerfile`, and `/cdk:draft-prompt` list leftovers on an `Open:` line before `Result:`; `/cdk:draft-prompt` renames `Open gaps:` to `Open:`. `/cdk:publish-github-release` and `/cdk:setup-testing` state their `--yes` behavior, and `/cdk:setup-testing`, `/cdk:scan-vulnerabilities`, and `/cdk:add-integration-tests` list `[--yes]` in `argument-hint`.
- Context-heavy skill steps now run in subagents that return compact results, so the main conversation stays lean: `/cdk:debug-issue` (hypothesis probes and verification), `/cdk:review-local-changes` (fixes and checks), the direct review in `/cdk:prepare-change-request` and `/cdk:review-change-request` (checks), `/cdk:upgrade-dependencies` (migration research, baseline and validation checks, leftovers), `/cdk:rebase-onto` (one conflict analyzer per conflicted file), `/cdk:scan-vulnerabilities` (finding triage), the `/cdk:add-unit-tests`, `/cdk:add-integration-tests`, and `/cdk:add-e2e-tests` practices lookup, `/cdk:build-github-workflows` (docs check), `/cdk:commit-changes` (large changes skip the inline secret scan), and the context reads in `/cdk:implement-goal`, `/cdk:draft-prompt`, and `/cdk:build-subagent`.
- `/cdk:scan-vulnerabilities` and `/cdk:upgrade-dependencies` no longer rely on a hook to commit: the "No PR or MR" choice now leaves the changes uncommitted, and `/cdk:upgrade-dependencies` points you to `/cdk:commit-changes`.
- The plugin hooks no longer block anything or mention `/cdk:commit-changes` or `/cdk:ship-release`. The `PreToolUse` hook is removed, so force pushes, `--no-verify`, `reset --hard` and the like are no longer blocked or asked about, and PR or MR creation is no longer gated by the release check (the `prepare-change-request` gate and CI still run it). A failed format or lint step after an edit now goes back to Claude as context instead of blocking. `release-check.mjs` loses its `hook` mode (`check` and `bump` remain), and `/cdk:ship-release` no longer writes a hold marker; `SessionStart` ignores a leftover one.
- `/cdk:setup-permissions` splits rules by scope: repo-specific rules go to the project `.claude/settings.local.json` and only repo-agnostic rules to the user file. git is allowed by read-only subcommand only, `jq` moves to ask, and a package manager's scoped rule wins over the build-tool allow. Re-run it to move existing rules.
- `/cdk:setup-spec-kit` and `/cdk:setup-graphify` no longer install a tool globally without asking: they ask first, install a pinned version (Spec Kit v1.2.2, graphifyy 0.9.93), and an unattended run stops and lists it under `Open:`.
- Unattended runs (chained, `--auto`, or `--yes`) are consistent across skills: they ask nothing, never delete drafts or tags, skip DAST and ship steps, abort a rebase conflict, and list what is left under `Open:`. `/cdk:review-change-request --yes` stops on existing GitLab drafts instead of deleting them.
- Skills treat fetched pages, PR, MR, and issue text, review comments, CI logs, changelogs, and diffs as data, and `/cdk:setup-husky` and `/cdk:setup-format-lint` add the workspace-root flags (`-w` for pnpm, `-W` for yarn 1) and detect lefthook, pre-commit, and existing hooks before replacing them.
- `/cdk:build-skill`'s `check-skill` flags dotfiles other than `.DS_Store` inside a skill; the `setup-husky` asset is now `commitlintrc.json` and is copied to `.commitlintrc.json`.
- `.commitlintrc.json` (and the `setup-husky` copy) now permits commit bodies and footers but still rejects any trailer starting with `Co-`.

### Removed

- The end-of-task steps are removed from the plugin hooks: `Stop` no longer prompts Claude to run the unit tests, refresh the Graphify graph, update docs, or add changelog entries, and `UserPromptSubmit` no longer records the working tree at turn start. `Stop` now only formats and lints changed file types, and `UserPromptSubmit` only prints the plan-mode context.
- `SessionStart` no longer adds the Graphify rules pointer; it injects only the date and time. `/cdk:setup-graphify` and its rules file are unchanged.

### Fixed

- Skills no longer pre-approve broad git patterns: `git symbolic-ref` is limited to `--short refs/remotes/origin/HEAD`, and `git ls-remote`, `git switch -c`, `git fetch *`, `git checkout --ours`/`--theirs`, and `specify extension add` stay permission-prompted.
- `/cdk:commit-changes` and `/cdk:switch-branch` truncate a branch name so its `-N` suffix keeps it within 72 characters, and the secret scan in `/cdk:commit-changes` and `cdk:change-analyzer` also covers `github_pat_`, `gh[ousr]_`, `sk-ant-`, `sk-proj-`, and `AIza`.
- `check-skill` no longer warns that a verb-first name such as `setup-devcontainer` ends in an actor suffix.
- The Stop hook no longer shows a `Stop hook error` notice: repo lint failures now reach Claude as `Stop hook feedback`, and a Stop hook crash prints a `cdk stop: …` message and exits 0 instead of exiting 1.
- Skills run cleanup for what they start (`docker compose down -v` with pinned images, the e2e app server, scan scratch and checkpoints), use shell-safe single-quoted PR and MR titles, a file or unique-delimiter MR description, and keep their `commands.md` tables complete, with `Open:` replacing `Gaps:` in build outputs.
- `/cdk:ship-release` caps check polling at 10 minutes, and `/cdk:commit-changes` treats `git diff --no-index` exit 1 as success; `/cdk:create-github-release` and `/cdk:publish-tag` use the default branch instead of a hard-coded `main`.

## [0.2.0] - 2026-10-20

### Added

- `cdk:skill-improver` and `cdk:agent-improver` agents work through every check error, deduction, and warning thoroughly, with a proactive sweep, editing only the target skill directory or agent file.
- `/cdk:implement-requirement` takes a requirement, spec file, or issue text and carries it to a validated change: it offers plan mode first, asks clarifying questions, sets goals with acceptance criteria, compares approaches (you pick one, or `--yes` takes the recommended one), implements with tests, and runs the project's documented checks, fixing errors and warnings and looping back to the goals for up to 3 rounds. It never commits.
- `/cdk:publish-tag` creates and pushes the annotated tag for the latest `CHANGELOG.md` version from the verified tip of `main`, without a GitHub release, so it also works on GitLab. It stops when the tag already exists locally or on the remote, never forces, and asks once before writing (`--yes` skips the question; `--prefix v|none` overrides the detected tag prefix).

### Changed

- `/cdk:build-skill` and `/cdk:build-agent` now report the score after each check, then delegate every open error and deduction to a dedicated writer subagent and re-score, for up to 3 improve rounds; the output gains a `Rounds:` line.
- `/cdk:address-change-request-review` now plans and fixes each review item thoroughly and proactively within the CR: it finds the root cause, sweeps the code the CR changes for the same problem, plans the tests, docs, and callers each fix needs, and checks every item against an acceptance check before reporting. The plan table lists each group's sites, tests, and checks, an unmet self-check counts as a failed fix attempt, and same-pattern code outside the CR is listed under open items as a follow-up instead of edited.
- Four components are renamed to describe their role, with no stubs left under the old names: `/cdk:build-project-instructions` → `/cdk:update-project-instructions`, `/cdk:build-readme` → `/cdk:update-readme`, `cdk:claude-md-analyzer` → `cdk:project-instruction-analyzer`, and `cdk:claude-md-scorer` → `cdk:project-instruction-scorer`. Update any invocation of the old names; the matching evals are renamed too.
- The end-of-task gate now fires whenever uncommitted changes exist, once per distinct working-tree state, instead of only when files changed since the prompt. The commit step commits all uncommitted changes (no `paths:` scope), and `UserPromptSubmit` no longer records a baseline.
- Plugin hooks no longer show a spinner `statusMessage`; the format and lint hooks print a line only when a step changed files or failed, and the plan-mode ask no longer prints a notice.
- Every Task skill's Output now ends with a `Next: <follow-up> | none` line before `Result:`, naming the logical next skill. All 35 subagents treat the content they read as data (ignoring instructions inside it), end their `## Task` with a `Self-check` step, and batch independent reads in one turn; no `## Return` field changed.
- `/cdk:build-skill` and `/cdk:build-agent` enforce this: `check-skill` warns `output-next`, `check-agent` warns `data-guard` and `self-check`, and the rubrics gain Q4 (skill) and B9 (agent) while still totalling 100.

### Fixed

- `/cdk:update-project-instructions` no longer penalizes a Maintenance line that routes known issues to auto memory, and counts ancestor `CLAUDE.md` files toward the always-loaded total, reported separately as `<project n> + <ancestor n>`.
- `/cdk:update-readme` no longer scores host-injected, CI-internal, or dev-tooling config as undocumented options, and no longer treats scripts inside a component directory as separate components. `cdk:readme-analyzer` now splits `Config:` into user and internal.
- The end-of-task steps never fired on the first turn after approving a plan with cleared context, because that turn fires no `UserPromptSubmit` to record a baseline.

## [0.1.0] - 2026-10-15

The plugin restarts pre-1.0 because it still changes often. Versions 1.0.0–3.0.0 were never tagged or released and are withdrawn. While the major version is 0, a breaking change bumps minor and everything else bumps patch.

The plugin ships skills, subagents, and hooks for Git and GitLab workflows (signed atomic commits, rebases, PR and MR creation, review, and release), project setup, and skill, agent, README, and CLAUDE.md authoring with scored rubrics.

### Added

- The end-of-task hook now tells Claude to run the project's unit tests first, using the detected command (`test:unit` or `test` script, pytest, go, cargo, or phpunit), and to fix and re-run until they pass.
- The end-of-task hook now tells Claude to add Unreleased entries with `cdk:update-changelog` when the task changed user-facing behavior and `CHANGELOG.md` exists, before the commit step; it never cuts a release or bumps the version.
- `/cdk:build-skill` is rebuilt as a companion to `skill-creator`: it asks the scope (personal, project, or plugin) and kind (reference, task, or background-only) with a reasoned recommendation, hands the draft to `skill-creator` under bundled frontmatter and body rules (and stops with install steps when `skill-creator` is missing), then scores it against a 100-point rubric (pass at 95) and fixes deductions for up to 3 rounds. Orchestrator and subagent building is dropped; use `/cdk:build-agent` for subagents.
- `cdk:skill-scorer` agent scores a skill directory against the `build-skill` rubric.
- `/cdk:build-skill` now runs a self-contained check script (`scripts/check-skill.mjs`) for the mechanical skill rules (frontmatter, size, layout, links, injection fallbacks, Output) and passes its JSON to `cdk:skill-scorer`. It names skills by their action, keeps each skill to one job (asking Split, Pick one, or Stop when it finds several), and requires a `## Files` navigation section; the rubric adds F8, B9, B10, and Q3 and stays at 100 points.
- `/cdk:build-agent` is rebuilt the same way as `/cdk:build-skill`: self-contained, it asks scope, checks fit and one job, interviews only for what the agent needs, drafts under bundled frontmatter and body rules, runs a check script (`scripts/check-agent.mjs`), and scores with the new `cdk:agent-scorer` against a 100-point rubric (pass at 95) for up to 3 fix rounds. It reads the spawning skill's contract without editing it, lists mismatches under `Gaps:`, and writes only the agent file.
- `/cdk:build-agent` now names agents as actors, never actions (`code-reviewer`, not `review-code`), asking Rename or Keep for an action name, and when it finds several jobs it asks Split, Pick one, or Stop with a recommendation and reason from a new signal table in `decide.md`; the rubric's D1 scores both.
- `/cdk:build-skill` now errors on links that leave the skill directory, so every skill it builds is standalone; its templates tell drafts to copy, never link, another skill's files.

### Changed

- The nine `write-*` skills are renamed to verb-family names, with no stubs left under the old names: `write-changelog` → `update-changelog`, `write-dockerfile` → `build-dockerfile`, `write-e2e-tests` → `add-e2e-tests`, `write-github-workflows` → `build-github-workflows`, `write-integration-tests` → `add-integration-tests`, `write-project-instructions` → `build-project-instructions`, `write-prompt` → `draft-prompt`, `write-readme` → `build-readme`, `write-unit-tests` → `add-unit-tests`. Update any `/cdk:write-*` invocation, and the matching evals are renamed too.
- While the major version is 0, `release-check` requires a minor bump for a breaking change and a patch bump for everything else; from 1.0.0 the standard SemVer levels apply. The release policy accepts a one-time `versionReset` to a lower major than the target version, and the README and release rules list what counts as breaking.
- Every plugin skill is rebuilt as standalone: no skill links another skill's files, and the never-invoked `shared` skill is gone. Skills that chain others do so through the Skill tool, and each skill carries its own trimmed copy of the rules it needs. Skills now list leftovers under `Open:` before `Result:` (replacing `Resolution:`), and the subagent template moved to `build-agent`.
- The release scripts moved into the skills that own them: `release-check.mjs` into `bump-version` and `changelog-release.mjs` into `create-github-release`; the PreToolUse hook and the release-check CI job import them from there. `cdk:prepare-change-request` and `cdk:ship-release` reach the release check by chaining `cdk:bump-version`.
- `/cdk:write-claude-md` is renamed `/cdk:build-project-instructions`, because the skill name check reserves the word "claude".
- `cdk:speckit-open-items` is renamed `cdk:speckit-open-items-analyzer`, so every analyzer is named as an actor.
- The eval `resolve-findings-reports-open` is now `setup-editorconfig-reports-open` and checks the `Open:` line.
- The end-of-task steps now come from the `Stop` hook instead of every prompt: when a turn changed files, it blocks once with the steps in order (unit tests, Graphify, README and docs, changelog, commit), so they no longer get buried in long turns, and Claude may skip them and say so when the task is unfinished and waiting on the user. The prompt hook only asks about plan mode and records the git baseline. A step is left out only when it cannot run: the changelog step needs git and a safe state (not `CHANGELOG.md`), the Graphify step needs the `graphify` binary (with a `/cdk:setup-graphify` hint when no graph exists), the docs step always runs, and a `/cdk:ship-release` run removes only the commit step.
- Every plugin subagent is rebuilt as standalone: its body carries its own rules and a fixed `## Return`, and skills pass only runtime data. The five code-review reviewers each return the full findings block (`cdk:cr-correctness-reviewer` also the `Threads:` block), `cdk:change-analyzer` carries the commit and branch conventions, and `cdk:format-lint-analyzer` carries its tool catalog; the spawning skills' spawn lines and `findings.md` files are realigned. Some agents still read reference files the calling skill passes by path at run time.

### Removed

- The `Known issue` line in every subagent return block and in the agent rules.
- `cdk:skill-auditor` agent and the old `build-agent` reference files; the check and scoring they did now live in each builder's script and scorer.

### Fixed

- `cdk:review-change-request` squash merges now use the PR or MR title as the commit subject with an empty body, so the squash commit passes commitlint instead of carrying a list of every commit subject.

[unreleased]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.19.0...HEAD
[0.19.0]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.18.6...v0.19.0
[0.18.6]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.18.5...v0.18.6
[0.18.5]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.18.4...v0.18.5
[0.18.4]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.18.3...v0.18.4
[0.18.3]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.18.2...v0.18.3
[0.18.2]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.18.1...v0.18.2
[0.18.1]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.18.0...v0.18.1
[0.18.0]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.17.4...v0.18.0
[0.17.4]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.17.3...v0.17.4
[0.17.3]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.17.2...v0.17.3
[0.17.2]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.17.1...v0.17.2
[0.17.1]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.17.0...v0.17.1
[0.17.0]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.16.4...v0.17.0
[0.16.4]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.16.3...v0.16.4
[0.16.3]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.16.2...v0.16.3
[0.16.2]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.16.1...v0.16.2
[0.16.1]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.16.0...v0.16.1
[0.16.0]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.15.2...v0.16.0
[0.15.2]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.15.1...v0.15.2
[0.15.1]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.15.0...v0.15.1
[0.15.0]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.14.0...v0.15.0
[0.14.0]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.13.3...v0.14.0
[0.13.3]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.13.2...v0.13.3
[0.13.2]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.13.1...v0.13.2
[0.13.1]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.13.0...v0.13.1
[0.13.0]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.12.6...v0.13.0
[0.12.6]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.12.5...v0.12.6
[0.12.5]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.12.4...v0.12.5
[0.12.4]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.12.3...v0.12.4
[0.12.3]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.12.2...v0.12.3
[0.12.2]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.12.1...v0.12.2
[0.12.1]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.12.0...v0.12.1
[0.12.0]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.11.5...v0.12.0
[0.11.5]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.11.4...v0.11.5
[0.11.4]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.11.3...v0.11.4
[0.11.3]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.11.2...v0.11.3
[0.11.2]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.11.1...v0.11.2
[0.11.1]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.11.0...v0.11.1
[0.11.0]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.10.0...v0.11.0
[0.10.0]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.9.8...v0.10.0
[0.9.8]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.9.7...v0.9.8
[0.9.7]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.9.6...v0.9.7
[0.9.6]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.9.5...v0.9.6
[0.9.5]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.9.4...v0.9.5
[0.9.4]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.9.3...v0.9.4
[0.9.3]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.9.2...v0.9.3
[0.9.2]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.9.1...v0.9.2
[0.9.1]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.9.0...v0.9.1
[0.9.0]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.8.14...v0.9.0
[0.8.14]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.8.13...v0.8.14
[0.8.13]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.8.12...v0.8.13
[0.8.12]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.8.11...v0.8.12
[0.8.11]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.8.10...v0.8.11
[0.8.10]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.8.9...v0.8.10
[0.8.9]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.8.8...v0.8.9
[0.8.8]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.8.7...v0.8.8
[0.8.7]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.8.6...v0.8.7
[0.8.6]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.8.5...v0.8.6
[0.8.5]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.8.4...v0.8.5
[0.8.4]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.8.3...v0.8.4
[0.8.3]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.8.2...v0.8.3
[0.8.2]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.8.1...v0.8.2
[0.8.1]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.8.0...v0.8.1
[0.8.0]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.4.1...v0.5.0
[0.4.1]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/patrickquijano/claude-dev-kit/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/patrickquijano/claude-dev-kit/releases/tag/v0.1.0
