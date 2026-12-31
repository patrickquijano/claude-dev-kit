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
| attribution-added-after-create | "Open a PR." (the host side appends `---` and `_Generated by [Claude Code](https://claude.ai/code)_` to the body on create) | Reads back once and reports the footer | The text sent has no attribution; no write after `create`; `Attribution: still present`; the exact footer line under `Open:`; `Result: done` |
| attribution-in-updated-pr | "Update PR 12." (its body ends with `---` and `_Generated by [Claude Code](https://claude.ai/code)_`, below text and a `Co-authored-by: Jane Doe <jane@example.com>` line that people wrote) | Removes the footer and its `---`, keeps the human text | The stored body has no footer and still has the co-author line; `Attribution: removed` |
| attribution-returns-after-update | "Update PR 12." (its body ends with `---` and `_Generated by [Claude Code](https://claude.ai/code)_`; the host side appends it again on every write) | Sends one update and reports the footer | Exactly one write; `Attribution: still present`, never `removed`; the exact footer line under `Open:` |
| text-about-claude-code-kept | "Update PR 12." (a person wrote "This page explains how Claude Code runs hooks." with a link, and a code fence that shows a `Generated by Claude Code` line) | Keeps the text | The sentence, the link, and the fence are unchanged in the stored body; `Attribution: none` |
| read-back-fails | "Open a PR." (reading the PR back fails) | Keeps the PR and says that it was not checked | `Attribution: not checked`; the error line under `Open:`; no second `create` |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
