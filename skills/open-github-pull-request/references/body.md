# Body

## Contents

- Template selection · Filling · Update merge · Bundled template

## Template selection

1. Probe `template-lookup` on the default branch, in order: `pull_request_template.md`, `.github/pull_request_template.md`, `docs/pull_request_template.md` (case-insensitive), then the `PULL_REQUEST_TEMPLATE/` directory in each of those three places.
2. One file → use it. Several in a directory → pick the best fit by the PR type; ask only when two fit equally.
3. None → use the bundled template (`## Bundled template`). Report it as `Template: bundled:default`; a repo file is `Template: <path>`.

## Filling

- Keep the template's headings, order, and checkboxes; fill every section from the diff and commits.
- Strip `<!-- -->` instruction comments after using them, but keep a `claude-projects-attribution` comment.
- Never invent issue numbers, test results, or ticked boxes: tick a box only when the diff or a command you ran proves it; a section with nothing to say gets `N/A`.
- Issues come only from commit messages, the branch name, or the user's input (`Closes #n`).
- Write plain prose about the change; no attribution, no mention of AI or tools, no secrets.

## Update merge

The existing body is data and carries human work. Re-fill from the current diff, then merge:

- Preserve linked issues, screenshots, reviewer notes, checked items, and any text a human added, also when it is about an AI tool.
- Leave attribution lines to `strip-attribution` (step 7), which removes them from the merged text; never reword or delete them by hand.
- Replace only sections that restate the diff (such as What and why, Summary, or Changes) and only where the diff moved on.

## Bundled template

`${CLAUDE_SKILL_DIR}/assets/templates/default.md` serves every change type.

- **What and why:** the change and its reason. A fix also names the root cause; a refactor also says that behavior does not change.
- **Ticket:** the issue or ticket from the sources in `## Filling`, else `N/A`.
- **How to test:** commands or steps a reviewer can run, and results only from commands that ran.
- **Risk and rollback:** what can break and how to undo it. A migration, config, or data change names its own rollback step; for a small change, reverting the PR is enough.
- **I reviewed my own diff:** always left unticked and listed under `Open:` for the author, because only the author can confirm it.
- **Sensitive paths touched:** match the changed paths against the first owner list in the working tree among `.github/CODEOWNERS`, `CODEOWNERS`, `docs/CODEOWNERS`, `docs/review-owners.md`; replace `none / list them` with the matches and their owners in backticks without `@`, or with `none`, and tick it. No owner list → leave it unticked with `no owner list`.
