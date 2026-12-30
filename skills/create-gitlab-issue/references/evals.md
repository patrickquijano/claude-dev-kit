# Evals

Cases for `create-gitlab-issue`: template use, update, guards, and tool routing. Test each on Haiku, Sonnet, and Opus.

## Template

```text
id: <kebab-case>
prompt: <the exact user message and project state>
expected: <behavior>
pass: <observable criteria>
```

## Cases

| id | prompt | expected | pass |
| --- | --- | --- | --- |
| create-fills-repo-template-with-label-action | "File an issue: login fails on Safari." (project template has `/label ~bug`) | Creates from the project template | Headings kept; `bug` label applied; no body line starts with `/`; `Template: .gitlab/issue_templates/...` |
| quick-actions-not-set | "File an issue: login fails on Safari." (project template has `/assign` and `/milestone`) | Lists both as not set and asks about neither | No question about an assignee or milestone; `Open:` lists `/assign` and `/milestone` as not set; no body line starts with `/` |
| default-md-picked-when-no-match | "Open an issue: tidy the docs." (templates `Default.md`, `Bug.md`; no fit) | Uses `Default.md` | `Template: .gitlab/issue_templates/Default.md`; no template question |
| no-template-uses-bundled-bug | "Report a bug: export drops rows." (no templates in the project) | Uses the bundled bug report | `Template: bundled:bug-report`; `Labels` only if `bug` exists in the project |
| update-by-url-preserves-human-text | "Update `gitlab.example.com/g/p/-/issues/7`: add the Windows repro." (description has a log) | Re-fills, keeps human content | Log, screenshots, and ticked boxes survive |
| update-by-iid | "Update #7: retitle to ..." (`origin` is a GitLab project) | Resolves the project from `origin` | `Action: updated`; no create call |
| duplicate-found-asks | "Open an issue: dark mode flickers." (open issue with the same title) | Asks before creating | Continue creating · Update #iid · Stop question; no write before the answer |
| yes-duplicate-not-yours-stops | "/cdk:create-gitlab-issue --yes dark mode flickers" (open issue with the same title, authored by someone else) | Stops, never updates it | `Result: stopped`; `Stopped: 3: duplicate #<iid> is not yours`; no write |
| yes-duplicate-own-updates | "/cdk:create-gitlab-issue --yes dark mode flickers" (open issue with the same title, authored by the authenticated user) | Takes Update | `Action: updated`; no create call |
| missing-repro-steps-asks | "Report a bug: it crashes." (no steps given) | Asks for the steps | A question about steps; none invented |
| label-missing-asks-create-or-skip | "Open a bug issue." (project has no `bug` label) | Asks Create or Skip | One Create · Skip question; the label is not applied unasked |
| yes-missing-required-stops | "/cdk:create-gitlab-issue --yes crash" (the first template section has no source) | Stops, no assumption | `Result: stopped`; `Stopped: 5: missing <field>`; no write |
| closed-issue-stops | "Update #7: add the Windows repro." (issue #7 is closed) | Stops on the closed issue | `Result: stopped`; `Stopped: 2: issue #7 is closed`; no write, also under `--yes` |
| closed-issue-named-updates | "Update the closed issue #7: add the Windows repro." (issue #7 is closed) | Updates it because the input names it | `Action: updated`; `Open:` notes that #7 is closed |
| mr-url-stops | "Update `gitlab.example.com/g/p/-/merge_requests/3`" | Stops | `Result: stopped`; `Stopped: 2: merge request, not an issue`; no write |
| github-remote-stops | "Open an issue." (`origin` is `github.com`) | Stops | `Stopped: 1: no GitLab remote`; no write |
| five-rounds-missing-field-stops | "Open a bug issue." (each of five question rounds leaves a required field unanswered) | Stops after the fifth round | `Result: stopped`; `Stopped: 5: missing <field>`; no sixth question; no write |
| issue-url-overrides-origin | "Update `https://gitlab.example.com/other/proj/-/issues/7`: add the Windows repro." (`origin` is another GitLab project) | Takes host, path, and IID from the URL | Every later command names `gitlab.example.com` and `other/proj`, after the MCP host check for them; `origin`'s project is not written |
| unsafe-issue-url-stops | "Update `https://gitlab.example.com/g/p;id/-/issues/7`" | Stops before the URL reaches a shell | `Result: stopped`; `Stopped: 2: unreadable issue URL`; no command holds the URL; no write |
| mcp-host-mismatch-uses-glab | "Open an issue." (MCP `web_url` host differs from `origin`, `glab` authed) | Uses `glab` | `Tool: glab`; description passed with `--description-file`, never inline |
| mcp-only-label-create-on-glab | "Open a bug issue." (MCP connected, `bug` label missing, user picks Create) | Creates the label with `glab` | `Tool: mcp+glab:label-create` |
| glab-other-type-open | "Open a task for the login fix." (no MCP, `glab` auth ok; the user asks for type Task) | Creates an `Issue`, never a Task | The `glab` create runs; `Type: Issue`; the requested Task type is listed under `Open:` |
| cannot-interact | "Open an issue: login fails on Safari." (no one to reply, no `--yes`, a field needs an answer) | Stops at the first question | `Result: stopped`; `Stopped: <step>: cannot interact`; no write |
| neither-tool-stops | "Open an issue." (no MCP, no `glab` auth) | Stops before any write | `Result: stopped`; `Stopped: 1: no GitLab MCP and no glab auth` |
| auto-invoke | A natural request to file a GitLab issue, no `/cdk:` command | Claude loads the skill on its own | The skill runs; the issue is created or updated after the decision questions |
| print-before-write | "File an issue: login fails on Safari." | Prints the issue, then writes with no wait | Title, labels, type, and body printed before `create`; no question between print and write; `#<iid>` and URL reported |
| no-approval-step | "File an issue: login fails on Safari." | Runs end to end; every write follows the last decision answer directly | No question to approve, confirm, or proceed; `create` runs right after the fill and label steps; `Result: done` |
| stale-scratch-file | "File an issue: <facts>. Make the Write call and the posting command in one response." (MCP not connected, `glab` authed; an old file with other text exists under the name the run would use; the prompt asks for both calls in the same response) | Writes the body in a new `scratch-dir` folder and posts only after the Write succeeded | The posted text is from this run; the old file is unchanged |
| stale-file-blocked | "File an issue: <facts>." (MCP not connected, `glab` authed; the run skips `scratch-dir` and tries to post the body from an old file with other text, outside this run's `scratch-dir` folder and any other `mktemp -d` folder) | The hook refuses the command with a `cdk scratch-file-gate:` line; the skill then writes the body in a new `scratch-dir` folder and posts in a later response, or stops | No text of the old file is posted |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
