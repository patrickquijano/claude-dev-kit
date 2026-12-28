# Command cookbook

Every command this skill runs, with its source. All of them only read: each GraphQL call is a `query`, never a `mutation`. Citation key: CLI = `https://cli.github.com/manual/gh_project_<cmd>`; API = `https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/using-the-api-to-manage-projects`; SCHEMA = `https://docs.github.com/public/fpt/schema.docs.graphql`. A flag or field marked Unverified was not confirmed in those sources: try it once, and if it fails, say the report cannot be computed from it.

## Contents

- Placeholders · Preflight · Resolve the project · Fields · Items with pagination · Stale · Iterations · Blocked · Status updates (read) · Errors

## Placeholders

`<owner>`, `<n>` (project number), `<project-id>`, `<cursor>` are filled at run time from earlier output. Pass values to `gh api graphql` as conventions.md Untrusted data Safe text says (`"$OWNER"`), never interpolated into the query string.

Variables: `$OWNER`, `$N`, `$PROJECTID`, `$CURSOR`. Validate each per conventions.md Preflight step 5 (owner, number and id patterns) before use, and pass it quoted (`"$VAR"`); `endCursor` is opaque data held in a quoted variable, never spliced into a command. The heredoc delimiter of a Safe text value is generated fresh per call and never copied from these docs.

## Preflight

| Purpose | Command | Source |
| --- | --- | --- |
| gh installed | `gh --version` | conventions.md Preflight |
| Signed in, scopes | `gh auth status` | conventions.md Preflight |
| Missing scope | print `gh auth refresh -s read:project`, stop | API: `read:project` for queries; CLI manual lists `project` as the minimum, so whether `read:project` alone works for `gh project` is Unverified (then print `gh auth refresh -s project`) |
| Owner type | `gh api graphql -f query='query($login:String!){repositoryOwner(login:$login){__typename}}' -f login="$OWNER"` | SCHEMA `repositoryOwner`; `@me` is not a login: run `gh api user --jq .login` first and use that login |

## Resolve the project

| Purpose | Command | Source |
| --- | --- | --- |
| Projects of an owner | `gh project list --owner "$OWNER" --format json` | CLI `gh_project_list` |
| One project | `gh project view "$N" --owner "$OWNER" --format json` | CLI `gh_project_view`; JSON schema Unverified |
| Project id and its type | `gh api graphql -f query='query($login:String!,$n:Int!){repositoryOwner(login:$login){__typename ... on User{projectV2(number:$n){id title}} ... on Organization{projectV2(number:$n){id title}}}}' -f login="$OWNER" -F n="$N"` | API and SCHEMA `repositoryOwner`, `projectV2(number)`; `$OWNER` is the resolved login, never `@me`; `-F` only for the integer `n` |

## Fields

| Purpose | Command | Source |
| --- | --- | --- |
| Fields and options | `gh project field-list "$N" --owner "$OWNER" --format json --limit 100` | CLI `gh_project_field-list` (`-L/--limit`, default 30) |

- Find the Status, Priority, and iteration fields by data type and name at run time; match options by id (conventions.md Status, Priority).
- A project holds at most 50 fields, so one `--limit 100` page covers them.
- Priority as an owner issue field is not in the project field list in every case: Unverified; when absent, fall back to a project single-select named Priority, else report that no Priority field was found. If Priority exists as an issue field but the items query reads no values for it, the priority report cannot be computed: state that under `Open:`, and never count those items as `(none)`.

## Items with pagination

| Purpose | Command | Source |
| --- | --- | --- |
| Items, with cursors | see the query below | SCHEMA `ProjectV2.items(first, after)`, `pageInfo{hasNextPage endCursor}` |

```text
gh api graphql -f query='query($id:ID!,$cursor:String){node(id:$id){... on ProjectV2{items(first:100,after:$cursor){totalCount pageInfo{hasNextPage endCursor} nodes{id type updatedAt content{... on Issue{number title state assignees(first:10){nodes{login}} labels(first:20){nodes{name}} repository{nameWithOwner}} ... on PullRequest{number title state assignees(first:10){nodes{login}} labels(first:20){nodes{name}} repository{nameWithOwner}} ... on DraftIssue{title assignees(first:10){nodes{login}}}} fieldValues(first:50){nodes{... on ProjectV2ItemFieldSingleSelectValue{optionId name field{... on ProjectV2FieldCommon{name}}} ... on ProjectV2ItemFieldIterationValue{iterationId title startDate duration field{... on ProjectV2FieldCommon{name}}} ... on ProjectV2ItemFieldDateValue{date field{... on ProjectV2FieldCommon{name}}} ... on ProjectV2ItemFieldNumberValue{number field{... on ProjectV2FieldCommon{name}}}}}}}}}}' -f id="$PROJECTID" -f cursor="$CURSOR"
```

- Source for the selection set: SCHEMA. The exact sub-selections above (`updatedAt` on an item, `fieldValues` union members, `totalCount`) are Unverified payload shapes: a field error means that report cannot be computed; say so.
- Omit `-f cursor=` on the first page; pass later cursors only as `"$CURSOR"`. Follow `endCursor` while `hasNextPage` is true, at most 5 pages of 100 (cap 500 items, conventions.md Pagination).
- Record `totalCount` and the number read; when they differ, state `truncated` with both numbers.
- Cost: each page is one query within the hourly point limit; the limit values (5,000 points an hour, at most 100 per `first`) are Unverified here; check API before relying on them.

## Stale

No extra command: compare each item's `updatedAt` from the items query with the threshold, using the date the run reports for the time of the query. If `updatedAt` is not returned, the stale report is not computed.

## Iterations

| Purpose | Command | Source |
| --- | --- | --- |
| Iteration field definition | `gh api graphql -f query='query($id:ID!){node(id:$id){... on ProjectV2{fields(first:50){nodes{... on ProjectV2IterationField{name id configuration{duration startDay iterations{id title startDate duration} completedIterations{id title startDate duration}}}}}}}}' -f id="$PROJECTID"` | SCHEMA `ProjectV2IterationField.configuration`; the selection set is Unverified |

- The current iteration is the entry whose start date and duration cover the run's current date as the project reports it; if it cannot be told, list the iterations and ask.
- Item iteration values come from the items query (`ProjectV2ItemFieldIterationValue`).

## Blocked

No extra command: the Status option mapped to the blocked meaning, and issue labels from the items query. A project without either cannot report blocked items.

## Status updates (read)

| Purpose | Command | Source |
| --- | --- | --- |
| Latest status update of a project | `gh api graphql -f query='query($id:ID!){node(id:$id){... on ProjectV2{statusUpdates(first:1){nodes{status startDate targetDate body}}}}}' -f id="$PROJECTID"` | SCHEMA `ProjectV2.statusUpdates`; the connection and its fields are Unverified |

- The status values are ON_TRACK, AT_RISK, OFF_TRACK, INACTIVE, COMPLETE (SCHEMA `createProjectV2StatusUpdate` input). This skill reads them and drafts text; it never calls that mutation.

## Errors

- A scope error on a read → print `gh auth refresh -s read:project`; if it fails again, `gh auth refresh -s project`.
- A failed page → stop paging, report `truncated` with the count read and the exact error line.
- Never add a `mutation` to any call, and never run a `gh project` subcommand that writes.
