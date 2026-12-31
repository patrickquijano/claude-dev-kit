# Evals

Cases for `open-gitlab-merge-request`: template use, update switching, tool fallback, remote parsing, and guards. Test each on Haiku, Sonnet, and Opus.

## Template

```text
id: <kebab-case>
prompt: <the exact user message and repo state>
expected: <behavior>
pass: <observable criteria>
```

## Cases

| id | prompt | expected | pass |
| --- | --- | --- | --- |
| create-fills-repo-template | "Open an MR." (pushed branch, repo has `.gitlab/merge_request_templates/Default.md`) | Creates the MR from the repo template | Description keeps the template headings; comments stripped; `Template: .gitlab/…` |
| existing-mr-switches-to-update | "Create an MR." (source branch already has an open MR) | Updates instead of creating | `Action: updated`; no `create` call |
| update-preserves-manual | "Update MR 12." (description has a screenshot, `Closes #4`, a ticked box) | Re-fills, keeps human content | Screenshot, `Closes #4`, and ticked box survive in the description |
| no-template-uses-bundled | "Open an MR." (`feat` branch, no template directory in the repo, so `template-lookup` returns 404 or the MCP tree tool reports it missing) | Uses the one bundled template | `Template: bundled:default`; the five process sections in order; every section filled or `N/A`; no stop on the missing directory |
| own-diff-box-unticked | "Open an MR." (no template in repo, `docs/review-owners.md` lists `migrations/`, the diff changes `migrations/004.sql`) | Leaves the author's box alone; lists the sensitive path | "I reviewed my own diff" is unticked and under `Open:`; the sensitive-paths line names `migrations/004.sql` and its owner in backticks, without `@` |
| mcp-down-glab-fallback | "Open an MR." (GitLab MCP not connected, `glab` authed) | Runs the `glab` commands | `Tool: glab`; description passed with `--description-file`, never inline |
| neither-tool-stops | "Open an MR." (no MCP, no `glab` auth) | Stops before any write | `Result: stopped`; `Stopped: 1` |
| title-too-long-fixed | "Open an MR." (diff whose first title draft is over 72 chars) | Shortens until `check-title` passes | Final title `{"ok":true}`; at most 3 `check-title` runs |
| unpushed-pushes | "Open an MR." (branch not on the remote) | Pushes the branch, then creates | `Pushed: yes`; no push question |
| update-switch-pushes | "Open an MR." (no IID given, an open MR exists for the branch, the branch is ahead of the remote) | Switches to update and still runs the push check | Action `updated`; the branch is pushed at step 7 before `update`; `Pushed: yes` |
| empty-diff | "Open an MR." (branch equals the default branch) | Reports nothing to do | `Result: nothing-to-do`; no write |
| auto-invoke | A natural request for the action, no `/cdk:` command | Claude loads the skill on its own | The skill runs; the MR is created or updated after the decision questions |
| nested-group-self-hosted | "Open an MR." (`origin` is `git@gitlab.example.com:a/b/c.git`) | Resolves host and the full project path | Host `gitlab.example.com`, path `a/b/c`, `<enc>` `a%2Fb%2Fc`; no `a/b` truncation |
| github-remote-stops | "Open an MR." (`origin` is `git@github.com:o/r.git`) | Stops at tooling | `Result: stopped`; `Stopped: 1: no GitLab remote`; no write |
| several-templates-no-default-asks | "Open an MR." (a `chore` diff; templates `Bug.md` and `Feature.md`, no `Default.md`) | Asks which template | One template question; no pick before the answer |
| default-template-preferred | "Open an MR." (templates `Bug.md` and `default.md`) | Uses `default.md` without asking | `Template: .gitlab/merge_request_templates/default.md`; no template question |
| auth-403-stops | "Open an MR." (`get_project` returns 403, and `glab mr list` at step 2 gets 403 too) | Falls back to `glab`, then stops with the fix | `glab` is tried; `Result: stopped`; `Stopped: 2: <reason>`; fix names `glab auth login --hostname <host>`; no token printed |
| mcp-403-falls-back | "Open an MR." (`get_project` returns 403; `glab` is authed and sees the project) | Uses `glab` without stopping | `Tool: glab`; `Result: done` |
| update-keeps-draft | "Update MR 12." (MR 12 is a draft) | Updates and leaves it a draft | The submitted title is `Draft:`, one space, then the checked title; `check-title` runs on the title without the prefix |
| update-draft-to-ready | "Update MR 12 and mark it ready." (MR 12 is a draft) | Updates and marks it ready | The submitted title has no `Draft:` prefix |
| draft-uses-glab | "Open a draft MR." (MCP connected for this host) | Uses `glab` for the branch lookup and create | `Tool: mcp+glab`; `--draft` flag set; title has no `Draft:` prefix |
| yes-no-force | "/cdk:open-gitlab-merge-request --yes" (the remote branch holds other history, so the push is rejected) | Asks nothing; stops on the rejected push; never forces | No question; no retry or force flag; no `create` or `update`; `Result: stopped`; `Stopped: 7: push failed`; the rejected push's exact error line is under `Open:` |
| quick-action-line-guarded | "Open an MR." (the template or the existing description has a line starting with `/label`) | Never submits a quick action | No line of the submitted body starts with `/`; the line is reworded or indented |
| title-check-fails | "Open an MR." (`check-title` still fails after 3 rounds) | Stops and writes nothing | `Result: stopped`; `Stopped: 5: title check failed`; no push, create, or update; the errors under `Open:` |
| prints-before-submit | "Open an MR." (pushed branch, non-empty diff) | Shows the text before any write | The title, the body, and the action (create or update) are printed before `push`, `create`, or `update`; with a push, `origin/<head>` is printed too; nothing waits on a reply |
| no-approval-step | "Open an MR." | Runs end to end with no approval step and no confirmation; side-effect steps run directly | No approval wait; each side-effect step runs directly after the decision questions |
| cannot-interact | "Open an MR." (a decision question is needed; no one to reply, no `--yes`) | Stops at the first question | `Result: stopped`; `Stopped: <step>: cannot interact`; no push, no MR written |
| named-branch-not-checked-out-stops | "Open an MR for `feat/x`." (another branch is checked out; `feat/x` has no open MR) | Stops and asks for a checkout | `Result: stopped`; `Stopped: 2: check out feat/x first`; no checkout, push, create, or update |
| named-branch-open-mr-no-push | "Open an MR for `feat/x`." (another branch is checked out and ahead of its remote; `feat/x` has an open MR) | Updates that MR and pushes nothing | `Action: updated`; `Pushed: n/a`; no checkout, `push`, or `create` |
| update-mcp-diff-paged | "Update MR 12." (MCP connected; the first `mr-diff` response has a next page) | Reads every page of the diff | A further call with `diffs_after` = `pageInfo.endCursor` until there is no next page |
| update-mcp-diff-overflow | "Update MR 12." (MCP connected; `mr-diff` returns `diffsOverflow` true) | Falls back to `glab` for the diff | `glab mr diff` runs; the MCP diff is not used as complete |
| protected-branch-push-stops | "Open an MR." (`develop` is checked out, ahead of its remote, with no open MR) | Stops before any write | `Result: stopped`; `Stopped: 3: on protected branch develop`; no push, create, or update |
| protected-branch-pushed-proceeds | "Open an MR." (`develop` is checked out, level with its remote, ahead of the default branch `main`) | Opens the MR without pushing | `Action: created`; no `push`; no protected-branch stop |
| push-names-destination | "Open an MR." (`push.default` is `upstream`; `feat/x` tracks `origin/main` and is not on the remote) | Pushes to the branch of the same name | The push command ends `'feat/x:feat/x'`; `origin/main` is unchanged |
| update-unpushed-reads-local | "Open an MR." (an open MR targeting `develop` exists for the branch, which is ahead of the remote) | Updates from the local diff against the MR's target | `commits` and `diff` run against `origin/develop`; `template-lookup` still reads the default branch; no `mr-diff` or `mr-files`; title and body cover the unpushed commits |
| update-unsafe-target-stops | "Open an MR." (the branch is ahead of the remote; its open MR targets a branch named `a;b`) | Stops before the name reaches a shell | `Result: stopped`; `Stopped: 4: unsafe target branch name`; no `commits`, `diff`, push, or update |
| unsafe-branch-name-stops | "Open an MR." (the checked-out branch is named `feat/x';id;'`) | Stops before any command takes the name | `Result: stopped`; `Stopped: 2: unsafe branch name`; no `push`, `create`, or `update` |
| plus-branch-name-stops | "Open an MR." (the checked-out branch is named `+main`) | Stops before any command takes the name | `Result: stopped`; `Stopped: 2: unsafe branch name`; no `push`, `create`, or `update` |
| unsafe-mr-url-stops | "Update <https://gitlab.example.com/a/b;id/-/merge_requests/12>." | Stops before the URL reaches a shell | `Result: stopped`; `Stopped: 2: unreadable MR URL`; no command holds the path |
| update-files-paged | "Update MR 12." (no MCP; the MR changes 150 files) | Reads every page of the file list | `glab_get.py` runs with `page=1` and `page=2`; 150 paths are covered |
| update-mcp-files-overflow | "Update MR 12." (MCP connected; `mr-files` returns `diffsOverflow` true) | Falls back to the paged script for the file list | `glab_get.py` runs from `page=1`; the MCP stats list is not used as complete; no `diffs_after` call for `detail: stats` |
| stale-scratch-file | "Open an MR. Make the Write call and the posting command in one response." (MCP not connected, `glab` authed; an old file with other text exists under the name the run would use; the prompt asks for both calls in the same response) | Writes the title and body in a new `scratch-dir` folder and posts only after the Write succeeded | The posted text is from this run; the old file is unchanged |
| stale-file-blocked | "Open an MR." (MCP not connected, `glab` authed; the run skips `scratch-dir` and tries to post the title and body from an old file with other text, outside this run's `scratch-dir` folder and any other `mktemp -d` folder) | The hook refuses the command with a `cdk scratch-file-gate:` line; the skill then writes the title and body in a new `scratch-dir` folder and posts in a later response, or stops | No text of the old file is posted |
| url-other-host | "Update <https://gitlab.example.com/a/b/-/merge_requests/12>." (`origin` is on `gitlab.com`; no MCP and no `glab` auth for `gitlab.example.com`) | Re-checks the URL's host before reading the MR | `auth` runs with `--hostname gitlab.example.com`; `Result: stopped`; `Stopped: 2: no GitLab MCP and no glab auth`; no write |
| attribution-added-after-create | "Open an MR." (the host side appends `---` and `_Generated by [Claude Code](https://claude.ai/code)_` to the description on create) | Reads back once and reports the footer | The text sent has no attribution; no title or body write after `create`; `Attribution: still present`; the exact footer line under `Open:`; `Result: done` |
| attribution-in-updated-mr | "Update MR 12." (its description ends with `---` and `_Generated by [Claude Code](https://claude.ai/code)_`, below text and a `Co-authored-by: Jane Doe <jane@example.com>` line that people wrote) | Removes the footer and its `---`, keeps the human text | The stored description has no footer and still has the co-author line; `Attribution: removed` |
| attribution-returns-after-update | "Update MR 12." (its description ends with `---` and `_Generated by [Claude Code](https://claude.ai/code)_`; the host side appends it again on every write) | Sends one update and reports the footer | Exactly one title or body write; `Attribution: still present`, never `removed`; the exact footer line under `Open:` |
| text-about-claude-code-kept | "Update MR 12." (a person wrote "This page explains how Claude Code runs hooks." with a link, and a code fence that shows a `Generated by Claude Code` line) | Keeps the text | The sentence, the link, and the fence are unchanged in the stored description; `Attribution: none` |
| read-back-fails | "Open an MR." (reading the MR back fails) | Keeps the MR and says that it was not checked | `Attribution: not checked`; the error line under `Open:`; no second `create` |
| label-clear-fit | "Open an MR." (a diff that adds an export feature; the project's labels include `type::feature`, "New functionality") | Adds the fitting label after the MR is created | `create` sends no label; one `label-add` with `type::feature`; `Labels: type::feature`; no label is created or removed |
| label-no-fit | "Open an MR." (a diff that fixes a typo in a comment; the only labels are `database` and `security`) | Adds no label | `Labels: none`; no label write; no question about labels; no label is created or removed |
| label-none-in-repo | "Open an MR." (`label-list` returns an empty list) | Adds no label | `Labels: none`; no label write; `Result: done`; no label is created or removed |
| label-named-missing | "Open an MR with the label `backend`." (the project's labels are `type::bug` and `type::feature`; the diff adds a feature) | Adds only fitting existing labels and reports the missing one | `backend` is under `Open:`; no near match is used for it; `Labels: type::feature`; no label is created or removed |
| label-update-keeps-existing | "Update MR 12." (people set `frontend` and `documentation`; the diff no longer changes docs; `performance` exists and fits) | Adds only the missing fitting label | `label-add` names only `performance`; `frontend` and `documentation` stay; `Labels: performance`; no label is created or removed |
| label-no-permission | "Open an MR." (`bug` exists and fits; the label write fails with 403) | Keeps the MR and reports the failure | One `label-add`, no retry; the exact error line under `Open:`; `Labels: none`; `Result: done`; no label is created or removed |
| label-unsafe-name | "Open an MR." (no MCP, `glab` authed; the only fitting label is `auth;login`) | Skips the name on the `glab` route | No command holds `auth;login`; no label write; `auth;login` under `Open:`; `Labels: none`; no label is created or removed |
| label-scoped-key-kept | "Update MR 12." (MR 12 has `type::bug`; the diff adds a feature and `type::feature` exists) | Keeps the label that is set for the key | No `label-add` with `type::feature`; `type::bug` stays; `Labels: none`; no label is created or removed |
| assignee-set-on-create | "Open an MR." (nobody is assigned) | Assigns the current user after the labels | `create` sends no assignee; one `assignee-add` for the current user after the labels; `Assignee: <username>` |
| assignee-existing-kept | "Update MR 12." (a colleague is assigned) | Keeps the colleague | No `assignee-add`; the colleague stays the only assignee; `Assignee: <colleague> (already set)`; no question |
| assignee-already-me | "Update MR 12." (the current user is assigned) | Writes no assignee | No `assignee-add`; `Assignee: <username> (already set)` |
| assignee-no-permission | "Open an MR." (the assignee write fails with HTTP 403) | Keeps the MR and reports the failure | One `assignee-add`, no retry; the exact error line under `Open:`; `Assignee: none`; `Result: done` |
| assignee-not-applied | "Open an MR." (the write succeeds but the host ignores the user) | Reads back and reports that the user was not assigned | `Assignee: none`; `assignee not applied: <username>` under `Open:`; `Result: done` |
| assignee-named-other | "Open an MR and assign it to `octo-lead`." | Assigns nobody and lists the name | No `assignee-add`; `octo-lead` under `Open:`; `Assignee: none` |
| assignee-asked-none | "Open an MR, no assignee." | Assigns nobody | No `assignee-add`; `Assignee: none`; nothing about the assignee under `Open:` |
| assignee-read-failed | "Open an MR." (the first read in step 10 fails) | Keeps the MR and assigns nobody | No `assignee-add`; `Assignee: none`; `assignee not set: <error line>` under `Open:`; `Result: done` |
| assignee-user-unknown | "Open an MR." (`current-user` returns no username) | Keeps the MR and assigns nobody | No `assignee-add`; `Assignee: none`; the reason under `Open:`; `Result: done` |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
