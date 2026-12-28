# Field classification

Which tool sets which kind of value. Discover the real fields at run time with `field-list`; this table maps a field's type to the write path. Sources: CLI manual `https://cli.github.com/manual/gh_project_item-edit`; API guide `https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/using-the-api-to-manage-projects`; GraphQL schema `https://docs.github.com/public/fpt/schema.docs.graphql`.

## Contents

- Settable with item-edit · Settable with issue edit · GraphQL only · Read-only · Unsupported · Draft items · Rules

## Settable with item-edit

One field per call; flags `--text`, `--number`, `--date`, `--single-select-option-id`, `--iteration-id`, `--clear` (CLI manual, item-edit).

| Field type | Flag | Value | Source |
| --- | --- | --- | --- |
| Text | `--text` | string | CLI manual, item-edit |
| Number | `--number` | number | CLI manual, item-edit |
| Date | `--date` | `YYYY-MM-DD` | CLI manual, item-edit |
| Single select (incl. Status) | `--single-select-option-id` | option id from `field-list`, never the name | CLI manual, item-edit |
| Iteration | `--iteration-id` | iteration id from `field-list` | CLI manual, item-edit |
| Any of the above, clear | `--clear` | none | CLI manual, item-edit |

## Settable with issue edit

These live on the issue, not the project item; `item-edit` cannot set them (CLI manual, item-edit). Use `gh issue edit` on the linked issue (CLI manual, `gh issue edit`).

| Value | Flag | Notes |
| --- | --- | --- |
| Assignees | `--add-assignee`, `--remove-assignee` | logins from the user or the repo |
| Labels | `--add-label`, `--remove-label` | the label must exist in the repo |
| Issue type | `--type`, `--remove-type` | linked issue only; `--type` takes a name: resolve id and name together from the issue's repository owner's issue types |
| Milestone | `--milestone`, `--remove-milestone` | the milestone must exist in the repo |

## GraphQL only

| Field kind | Path | Status |
| --- | --- | --- |
| Multi-select | `updateProjectV2ItemFieldValue` with `multiSelectOptionIds` | Unverified: confirm with introspection before use |
| Issue fields (Priority, Effort, owner-defined) | `createIssueFieldValue`; REST `/repos/{owner}/{repo}/issues/{n}/issue-field-values` | Unverified: whether `item-edit` can set them |
| Iteration definitions (create or change) | `createProjectV2Field`, `updateProjectV2Field` | Field changes are out of scope for this skill |

## Read-only

Never write these; report the value only (API guide: assignees, labels, milestone, and repository cannot be set with `updateProjectV2ItemFieldValue`).

- Repository, linked pull requests, reviewers, parent issue, sub-issue progress, tracks, tracked by. Unverified: the full list; read the field's `dataType` from `field-list`.
- Created, updated, and closed timestamps on the content.

## Unsupported by the CLI

- Creating an ITERATION field: `field-create` takes `TEXT`, `SINGLE_SELECT`, `DATE`, `NUMBER` only (CLI manual, field-create). Field creation is out of scope here.
- Views, group-by, and sort-by (Unverified: group-by and sort-by inputs).
- Deleting an item, field, project, or view: refused; this skill never deletes.

## Draft items

- A draft carries a title, a body, and project field values; a draft cannot carry an issue type, labels, or a milestone (not documented as supported; inference). Draft assignees are set only through `updateProjectV2DraftIssue` (confirmed by schema, never run live). Convert it to an issue first for a type.
- Draft `title` and `body` change with `item-edit --title` and `--body` (CLI manual, item-edit).

## Rules

- Match a field and its options by id, never by name.
- A field whose type is not in the first table → do not guess a flag; classify it with this table, else report it under `Open:`.
- A project holds at most 50 fields (API guide); this skill adds none.
