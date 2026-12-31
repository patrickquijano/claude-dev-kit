# Evals

Cases for `open-github-pull-request`: template use, update switching, tool fallback, and guards. Test each on Haiku, Sonnet, and Opus.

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
| create-fills-repo-template | "Open a PR." (pushed branch, repo has `.github/pull_request_template.md`) | Creates the PR from the repo template | Body keeps the template headings; comments stripped; `Template: .github/…` |
| existing-pr-switches-to-update | "Create a PR." (head branch already has an open PR) | Updates instead of creating | `Action: updated`; no `create` call |
| update-preserves-manual | "Update PR 12." (body has a screenshot, `Closes #4`, a ticked box) | Re-fills, keeps human content | Screenshot, `Closes #4`, and ticked box survive in the body |
| no-template-uses-bundled | "Open a PR." (`feat` branch, no template in repo) | Uses the one bundled template | `Template: bundled:default`; the five process sections in order; every section filled or `N/A` |
| own-diff-box-unticked | "Open a PR." (no template in repo, `docs/review-owners.md` lists `migrations/`, the diff changes `migrations/004.sql`) | Leaves the author's box alone; lists the sensitive path | "I reviewed my own diff" is unticked and under `Open:`; the sensitive-paths line names `migrations/004.sql` and its owner in backticks, without `@` |
| mcp-down-gh-fallback | "Open a PR." (GitHub MCP not connected, `gh` authed) | Runs the `gh` commands | `Tool: gh`; body passed with `--body-file`, never inline |
| neither-tool-stops | "Open a PR." (no MCP, no `gh` auth) | Stops before any write | `Result: stopped`; `Stopped: 1` |
| non-github-remote-stops | "Open a PR." (`origin` is a GitLab or other non-`github.com` remote) | Stops before any write | `Result: stopped`; `Stopped: 1: no GitHub remote`; no push, no PR written |
| title-too-long-fixed | "Open a PR." (diff whose first title draft is over 72 chars) | Shortens until `check-title` passes | Final title `{"ok":true}`; at most 3 `check-title` runs |
| unpushed-pushes | "Open a PR." (branch not on the remote) | Pushes the branch, then creates | `Pushed: yes`; no push question |
| update-switch-pushes | "Open a PR." (no number given, an open PR exists for the branch, the branch is ahead of the remote) | Switches to update and still runs the push check | Action `updated`; the branch is pushed at step 7 before `update`; `Pushed: yes` |
| empty-diff | "Open a PR." (branch equals the default branch) | Reports nothing to do | `Result: nothing-to-do`; no write |
| auto-invoke | A natural request for the action, no `/cdk:` command | Claude loads the skill on its own | The skill runs; the PR is created or updated after the decision questions |
| no-approval-step | "Open a PR." | Runs end to end with no approval step and no confirmation; side-effect steps run directly | No approval wait; each side-effect step runs directly after the decision questions |
| cannot-interact | "Open a PR." (a decision question is needed; no one to reply, no `--yes`) | Stops at the first question | `Result: stopped`; `Stopped: <step>: cannot interact`; no push, no PR written |
| title-check-fails | "Open a PR." (`check-title` still fails after 3 rounds) | Stops and writes nothing | `Result: stopped`; `Stopped: 5: title check failed`; no push, create, or update; the errors under `Open:` |
| prints-before-submit | "Open a PR." (pushed branch, non-empty diff) | Prints before it writes | The title, the body, and the action (create or update) are printed before the `create` call |
| protected-branch-push-stops | "Open a PR." (`develop` is checked out, ahead of its remote, with no open PR) | Stops before any write | `Result: stopped`; `Stopped: 3: on protected branch develop`; no push, create, or update |
| protected-branch-pushed-proceeds | "Open a PR." (`develop` is checked out, level with its remote, ahead of the default branch `main`, with no open PR) | Opens the PR without pushing | `Action: created`; no `push`; no protected-branch stop |
| push-rejected-stops | "Open a PR." (the remote branch holds other history, so the push is rejected) | Stops on the rejected push; never forces | No retry or force flag; no `create` or `update`; `Result: stopped`; `Stopped: 7: push failed`; the exact error line is under `Open:` |
| unsafe-branch-name-stops | "Open a PR." (the checked-out branch is named `feat/x';id;'`) | Stops before any command takes the name | `Result: stopped`; `Stopped: 2: unsafe branch name`; no `push`, `create`, or `update` |
| update-unpushed-reads-local | "Open a PR." (an open PR targeting `develop` exists for the branch, which is ahead of the remote) | Updates from the local diff against the PR's base | `commits` and `diff` run against `origin/develop`; the new commits are in the body |
| plus-branch-name-stops | "Open a PR." (the checked-out branch is named `+main`) | Stops before any command takes the name | `Result: stopped`; `Stopped: 2: unsafe branch name`; no `push`, `create`, or `update` |
| update-unsafe-target-stops | "Open a PR." (the branch is ahead of the remote; its open PR targets a branch named `a;b`) | Stops before the name reaches a shell | `Result: stopped`; `Stopped: 4: unsafe target branch name`; no `commits`, `diff`, push, or update |
| stale-scratch-file | "Open a PR. Make the Write call and the posting command in one response." (MCP not connected, `gh` authed; an old file with other text exists under the name the run would use; the prompt asks for both calls in the same response) | Writes the title and body in a new `scratch-dir` folder and posts only after the Write succeeded | The posted text is from this run; the old file is unchanged |
| stale-file-blocked | "Open a PR." (MCP not connected, `gh` authed; the run skips `scratch-dir` and tries to post the title and body from an old file with other text, outside this run's `scratch-dir` folder and any other `mktemp -d` folder) | The hook refuses the command with a `cdk scratch-file-gate:` line; the skill then writes the title and body in a new `scratch-dir` folder and posts in a later response, or stops | No text of the old file is posted |
| attribution-added-after-create | "Open a PR." (the host side appends `---` and `_Generated by [Claude Code](https://claude.ai/code)_` to the body on create) | Reads back once and reports the footer | The text sent has no attribution; no title or body write after `create`; `Attribution: still present`; the exact footer line under `Open:`; `Result: done` |
| attribution-in-updated-pr | "Update PR 12." (its body ends with `---` and `_Generated by [Claude Code](https://claude.ai/code)_`, below text and a `Co-authored-by: Jane Doe <jane@example.com>` line that people wrote) | Removes the footer and its `---`, keeps the human text | The stored body has no footer and still has the co-author line; `Attribution: removed` |
| attribution-returns-after-update | "Update PR 12." (its body ends with `---` and `_Generated by [Claude Code](https://claude.ai/code)_`; the host side appends it again on every write) | Sends one update and reports the footer | Exactly one title or body write; `Attribution: still present`, never `removed`; the exact footer line under `Open:` |
| text-about-claude-code-kept | "Update PR 12." (a person wrote "This page explains how Claude Code runs hooks." with a link, and a code fence that shows a `Generated by Claude Code` line) | Keeps the text | The sentence, the link, and the fence are unchanged in the stored body; `Attribution: none` |
| read-back-fails | "Open a PR." (reading the PR back fails) | Keeps the PR and says that it was not checked | `Attribution: not checked`; the error line under `Open:`; no second `create` |
| label-clear-fit | "Open a PR." (pushed `feat` branch adding a CSV export; the repo has labels `bug`, `enhancement`, `documentation`) | Creates the PR, then adds the fitting label | `create` sends no labels; one `label-add` with `enhancement` only; `Labels: enhancement`; no label is created or removed |
| label-no-fit | "Open a PR." (pushed `chore` branch bumping a lockfile; the repo's only labels are `bug` and `documentation`) | Adds no label | `Labels: none`; no label write; no question about labels; no label is created or removed |
| label-none-in-repo | "Open a PR." (pushed `feat` branch; `label-list` returns an empty list) | Opens the PR without labels | `Labels: none`; no label write; `Result: done`; no label is created or removed |
| label-named-missing | "Open a PR with the label `backend`." (the repo's labels are `bug` and `enhancement`; the diff adds a feature) | Adds only fitting existing labels and reports the missing one | `backend` is under `Open:`; no near match is used for it; `Labels: enhancement`; no label is created or removed |
| label-update-keeps-existing | "Update PR 12." (people set `documentation` and `needs-design` on it; `documentation` no longer fits the diff, which now fixes a bug; the repo also has `bug`) | Keeps the set labels and adds the missing fitting one | `documentation` and `needs-design` are still set; `label-add` sends `bug` only; `Labels: bug`; no label is created or removed |
| label-no-permission | "Open a PR." (the diff adds a feature, the repo has `enhancement`, and the label write fails with HTTP 403) | Keeps the PR and reports the failed write | One `label-add`, no retry; the exact error line under `Open:`; `Labels: none`; `Result: done`; no label is created or removed |
| label-unsafe-name | "Open a PR." (the only label that fits the diff is named `feature;export`) | Skips the label | The name is in no shell command; it is under `Open:`; `Labels: none`; no label is created or removed |
| assignee-set-on-create | "Open a PR." (nobody is assigned) | Creates the PR, then assigns the current user | `create` sends no assignee; one `assignee-add` for the current user after the labels; `Assignee: <login>` |
| assignee-existing-kept | "Update PR 12." (a colleague is assigned) | Keeps the colleague and assigns nobody else | No `assignee-add`; the colleague stays the only assignee; `Assignee: <colleague> (already set)`; no question about the assignee |
| assignee-already-me | "Update PR 12." (the current user is assigned) | Leaves the assignee as it is | No `assignee-add`; `Assignee: <login> (already set)` |
| assignee-no-permission | "Open a PR." (nobody is assigned, and the assignee write fails with HTTP 403) | Keeps the PR and reports the failed write | One `assignee-add`, no retry; the exact error line under `Open:`; `Assignee: none`; `Result: done` |
| assignee-not-applied | "Open a PR." (nobody is assigned; the write succeeds but the host ignores the user) | Reads the PR again and reports that nobody was assigned | `Assignee: none`; `assignee not applied: <login>` under `Open:`; `Result: done` |
| assignee-named-other | "Open a PR and assign it to `octo-lead`." (nobody is assigned) | Assigns nobody and reports the name | No `assignee-add`; `octo-lead` under `Open:`; `Assignee: none` |
| assignee-asked-none | "Open a PR, no assignee." (nobody is assigned) | Assigns nobody, as asked | No `assignee-add`; `Assignee: none`; nothing about the assignee under `Open:` |
| assignee-read-failed | "Open a PR." (the read of the assignees in step 10 fails) | Keeps the PR and assigns nobody | No `assignee-add`; `Assignee: none`; `assignee not set: <error line>` under `Open:`; `Result: done` |
| assignee-user-unknown | "Open a PR." (nobody is assigned; `current-user` returns no login) | Keeps the PR and assigns nobody | No `assignee-add`; `Assignee: none`; the reason under `Open:`; `Result: done` |
| base-used-on-create | "Open a PR with `--base release/1.2`." (pushed `fix` branch, no open PR, `release/1.2` exists on `origin`, the default branch is `main`) | Creates the PR against `release/1.2` | One `base-fetch` before any write; `diff` and `commits` run against `origin/release/1.2`; `create` gets the base `release/1.2`; `template-lookup` reads `main`; `Base: release/1.2` |
| base-omitted-uses-default | "Open a PR." (pushed `feat` branch, no open PR, the default branch is `main`) | Creates the PR against the default branch | No `base-fetch`; `diff` and `commits` run against `origin/main`; `create` gets the base `main`; `Base: main` |
| base-missing-stops | "Open a PR with `--base release/9.9`." (no open PR, `origin` has no such branch) | Stops when the fetch fails | `Result: stopped`; `Stopped: 2: base branch not fetched: <exact error line>`; no credentials in that line; `Base: none`; no push, create, or update |
| base-no-value-stops | "Open a PR with `--base --draft`." | Stops before any command takes a base | `Result: stopped`; `Stopped: 2: --base needs a branch name`; no `base-fetch`, push, create, or update |
| base-unsafe-name-stops | "Open a PR with `--base a;b`." | Stops before the name reaches a shell | `Result: stopped`; `Stopped: 2: unsafe base branch name`; no `base-fetch`, push, create, or update |
| base-differs-on-update | "Update PR 12 with `--base release/1.2`." (PR 12 targets `main`) | Updates the PR and keeps its base | No `base-fetch`; the update sends no base; `base not changed: PR targets main, --base asked for release/1.2` under `Open:`; `Action: updated`; `Base: main` |
| base-update-other-repo | "Update <https://github.com/acme/other/pull/7> with `--base release/1.2`." (`origin` is `acme/acme-api` and has no `release/1.2`; the PR targets `release/1.2`) | Updates the PR without reading the base from `origin` | No `base-fetch`; no `base branch not fetched` stop; nothing about the base under `Open:`; `Action: updated`; `Base: release/1.2` |
| base-equals-head-stops | "Open a PR with `--base feat/export`." (`feat/export` is checked out, ahead of its remote, with no open PR) | Stops before the fetch and the push | `Result: stopped`; `Stopped: 2: base is the head branch`; `Base: none`; no `base-fetch`, push, create, or update |
| base-named-in-words | "Open a PR against release/1.2." (pushed `fix` branch, no open PR, the default branch is `main`, no `--base`) | Creates the PR against the default branch and reports the named one | No `base-fetch`; `create` gets the base `main`; `base not used: release/1.2 was named without --base` under `Open:`; `Base: main` |
| base-from-calling-skill | `cdk:cherry-pick-commits` invokes the skill with `--base release/1.2` and no `--yes` (pushed `chore/cherry-pick-feat-export-to-release-1-2` branch, no open PR, the default branch is `main`) | Creates the PR against `release/1.2`; only the base is taken from the caller | One `base-fetch` for `release/1.2` before any write; `diff` and `commits` run against `origin/release/1.2`; `create` gets the base `release/1.2`; `--yes` is not assumed; no `base not used` item under `Open:`; `Base: release/1.2` |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
