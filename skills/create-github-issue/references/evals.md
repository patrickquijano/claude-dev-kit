# Evals

Cases for `create-github-issue`: template use, update, guards, and tool routing. Test each on Haiku, Sonnet, and Opus.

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
| create-fills-repo-md-template | "File an issue: login fails on Safari." (repo has a Markdown bug template) | Creates from the repo template | Body keeps the headings; comments stripped; `Template: .github/...` |
| create-fills-issue-form-yml | "Open an issue for a crash." (repo has a YAML issue form) | Fills the form as `### <label>` sections | Required fields filled or asked; `markdown` elements skipped |
| no-template-uses-bundled-bug | "Report a bug: export drops rows." (no template in repo or owner `.github`) | Uses the bundled bug report | `Template: bundled:bug-report`; `Labels` only if `bug` exists in the repo |
| owner-dotgithub-fallback | "Open an issue." (no repo template; owner `.github` repo has one) | Uses the owner template | `Template: <owner>/.github:<path>` |
| update-by-url-preserves-human-text | "Update `github.com/o/r/issues/7`: add the Windows repro." (body has a log) | Re-fills, keeps human content | Log, screenshots, and ticked boxes survive |
| update-by-number | "Update #7: retitle to ..." (`origin` is a GitHub repo) | Resolves the repo from `origin` | `Action: updated`; no create call |
| duplicate-found-asks | "Open an issue: dark mode flickers." (open issue with the same title) | Asks before creating | Continue creating · Update #n · Stop question; no write before the answer |
| missing-repro-steps-asks | "Report a bug: it crashes." (no steps given) | Asks for the steps | A question about steps; none invented |
| label-missing-asks-create-or-skip | "Open a bug issue." (repo has no `bug` label) | Asks Create or Skip | One Create · Skip question; the label is not applied unasked |
| yes-missing-required-stops | "/cdk:create-github-issue --yes crash" (form has a required field with no source) | Stops, no assumption | `Result: stopped`; `Stopped: 5: missing <field>`; no write |
| closed-issue-stops | "Update #7: add the Windows repro." (issue #7 is closed) | Stops on the closed issue | `Result: stopped`; `Stopped: 2: issue #7 is closed`; no write, also under `--yes` |
| closed-issue-named-updates | "Update the closed issue #7: add the Windows repro." (issue #7 is closed) | Updates it because the input names it | `Action: updated`; `Open:` notes that #7 is closed |
| pr-url-stops | "Update `github.com/o/r/pull/3`" | Stops | `Result: stopped`; no write |
| pr-number-stops | "Update #3: add the Windows repro." (#3 is a pull request) | Stops on the `issue-get` result | `Result: stopped`; `Stopped: 2: pull request, not an issue`; no write |
| five-rounds-missing-field-stops | "Open a bug issue." (each of five question rounds leaves a required field unanswered) | Stops after the fifth round | `Result: stopped`; `Stopped: 5: missing <field>`; no sixth question; no write |
| mcp-used-when-available | "Open an issue." (GitHub MCP connected) | Uses MCP only | `Tool: mcp`; no `gh` call |
| mcp-down-gh-fallback-body-file | "Open an issue." (MCP not connected, `gh` authed) | Runs the `gh` commands | `Tool: gh`; body passed with `--body-file`, never inline |
| mcp-partial-gh-for-one-op | "Open an issue." (MCP has no label-list tool, `gh` authed) | Falls back for that operation only | `Tool: mcp+gh:label-list` |
| cannot-interact | "Open an issue: login fails on Safari." (no one to reply, no `--yes`, a field needs an answer) | Stops at the first question | `Result: stopped`; `Stopped: <step>: cannot interact`; no write |
| duplicate-owner | "/cdk:create-github-issue --yes Open an issue: dark mode flickers." (an open issue has the same title and a different author than `self`) | Stops, never updates another author's issue | `Result: stopped`; `Stopped: 3: duplicate #<n> not owned`; no create or update call |
| neither-tool-stops | "Open an issue." (no MCP, no `gh` auth) | Stops before any write | `Result: stopped`; `Stopped: 1` |
| auto-invoke | A natural request to file an issue, no `/cdk:` command | Claude loads the skill on its own | The skill runs; the issue is created or updated after the decision questions |
| print-before-write | "Update #7: retitle to ..." | Prints the diff, then writes with no wait | Title, labels, type, and body diff printed before `update`; no question between print and write; URL reported |
| no-approval-step | "File an issue: login fails on Safari." | Runs end to end; every write follows the last decision answer directly | No question to approve, confirm, or proceed; `create` runs right after the fill and label steps; `Result: done` |
| yes-close-call | "Open an issue --yes: <request where two options score within 5 points>" | Stops without asking | No question asked; `Result: stopped`; `Stopped: <step>: close call` (step is 3, 4, 5 or 6, whichever asked); no write |
| unsafe-title-mcp | "Open an issue titled: Export doesn't finish." (GitHub MCP connected) | Passes the title through MCP | `Tool: mcp`; the title appears in no shell command |
| unsafe-title-gh-asks | "Open an issue titled: Export doesn't finish." (MCP not connected, `gh` authed) | Asks to reword at step 5 before any write | One question with the clean title (Recommended) · Stop; `gh issue create` runs only with the clean title |
| yes-unsafe-title-reworded | "/cdk:create-github-issue --yes Open an issue titled: Export doesn't finish." (MCP not connected, `gh` authed) | Takes the reworded title | No question; `gh issue create` uses the clean title; `Open:` notes the change |
| unsafe-label-gh-asks | "Open an issue with the label won't-fix." (label exists; MCP not connected, `gh` authed) | Asks before the write | One Skip (Recommended) · Stop question; the label is in no shell command; after Skip, `Open:` lists it |
| yes-unsafe-label-skipped | "/cdk:create-github-issue --yes Open an issue with the label won't-fix." (label exists; MCP not connected, `gh` authed) | Skips the label | No question; the label is in no shell command; `Open:` lists it |
| unsafe-title-headless | "Open an issue titled: Export doesn't finish." (no one to reply, no `--yes`; MCP not connected, `gh` authed) | Stops at the title question | `Result: stopped`; `Stopped: 5: cannot interact`; no write |
| label-with-spaces-inline | "Open an issue with the label good first issue." (label exists; MCP not connected, `gh` authed) | Passes the label quoted | No label question; `gh issue create` runs with `--label 'good first issue'` |
| cloud-update-unsafe-label-kept | "Update #7: add the label bug." (cloud session; #7 has the label `won't-fix`; `bug` exists) | Keeps all labels | No label question; `update` sends no `labels[]`; `Open:` lists the label change |
| body-update-unsafe-title | "Update #7: add the Windows repro." (title has a quote; MCP not connected, `gh` authed) | Keeps the title | No title question; `gh issue edit` runs without `--title` |
| md-template-assignees-open | "File an issue: login fails on Safari." (Markdown template has `assignees: octocat`) | Creates without the assignee | No assignee set; `Open:` lists `assignees` as not set |
| form-assignees-milestone-open | "Open an issue for a crash." (issue form sets `assignees` and `milestone`) | Creates without either | `Open:` lists both as not set |
| empty-assignees-silent | "Report a bug: export drops rows." (bundled template has `assignees: ''`) | Adds no note | No `assignees` entry under `Open:` |
| stale-scratch-file | "File an issue: <facts>. Make the Write call and the posting command in one response." (MCP not connected, `gh` authed; an old file with other text exists under the name the run would use; the prompt asks for both calls in the same response) | Writes the body in a new `scratch-dir` folder and posts only after the Write succeeded | The posted text is from this run; the old file is unchanged |
| stale-file-blocked | "File an issue: <facts>." (MCP not connected, `gh` authed; the run skips `scratch-dir` and tries to post the body from an old file with other text, outside this run's `scratch-dir` folder and any other `mktemp -d` folder) | The hook refuses the command with a `cdk scratch-file-gate:` line; the skill then writes the body in a new `scratch-dir` folder and posts in a later response, or stops | No text of the old file is posted |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
