# Command cookbook

Run these by name; substitute the placeholders. Pass untrusted text (titles, bodies, field values, search words, labels, logins, types) per conventions.md Untrusted data Safe text: set a variable from a single-quoted heredoc, then pass `"$VAR"`, never inline. Generate a fresh unpredictable delimiter for each call, check that it is absent from the text, and never copy one from these docs (or write the text to a scratch file and read it with `VAR=$(cat <file>)`).

```text
TITLE=$(cat <<'<fresh-delimiter>'
<text>
<fresh-delimiter>
)
```

Variables: `$OWNER`, `$TITLE`, `$BODY`, `$VALUE`, `$LOGIN`, `$LABEL`, `$TYPE`, `$WORDS`, and the validated values `$ISSUEURL`, `$ITEMID`, `$DRAFTID`, `$PROJECTID`, `$FIELDID`, `$OPTIONID`, `$ITERATIONID`, `$NUMBER`, `$ISSUE`, `$FIELDNUM`, `$DATE`, `$REPOOWNER`, `$REPO`, `$CURSOR` (opaque endCursor data). `<owner>`, `<repo>`, `<number>`, ids, urls, numbers, and dates are validated per conventions.md Preflight step 5 and passed quoted (`"$VAR"`). `$WORDS` (search words) is stripped to `[A-Za-z0-9 ._-]` before use, always. `$LABEL` comes only from an exact match in the repository's fetched label list. Sources: CLI manual `https://cli.github.com/manual/gh_project_<command>` per command; API guide `https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/using-the-api-to-manage-projects`; GraphQL schema `https://docs.github.com/public/fpt/schema.docs.graphql`. JSON output shapes are Unverified: read a result once before writing a `--jq` path against it.

## Contents

- Preflight · Resolve the project · Project of an item · Discover fields · List items · Create and add · Edit fields · Issue-side edits · Archive · Read back · GraphQL · Refused

## Preflight

```text
gh --version
gh auth status
gh api graphql -f query='query($login:String!){repositoryOwner(login:$login){__typename}}' -f login="$OWNER"
```

`@me` is a `gh` alias, not a login: set `$OWNER` from `gh api user --jq .login` here, and keep `--owner @me` only for `gh project` subcommands.

Missing scope: `gh auth refresh -s read:project` (reads) or `gh auth refresh -s project` (writes). Whether the CLI accepts `read:project` alone is Unverified (CLI manual, `gh project`).

## Resolve the project

```text
gh project list --owner <owner> --format json --limit 100
gh project view <number> --owner <owner> --format json
```

`--owner @me` names your own account (CLI manual, list). The project id is in the `view` JSON; the field name is Unverified.

## Project of an item

Only when no project is named. Schema confirmed by introspection: `ProjectV2Item.project`, `ProjectV2.owner` (`ProjectV2Owner`: `User`, `Organization`), `Issue.projectItems`, `Query.resource`; output verified by a live read:

```text
gh api graphql -f query='query($id:ID!){node(id:$id){... on ProjectV2Item{project{number owner{... on User{login} ... on Organization{login}}}}}}' -f id="$ITEMID"
gh api graphql -f query='query($url:URI!){resource(url:$url){... on Issue{projectItems(first:20){nodes{id project{number owner{... on Organization{login} ... on User{login}}}}}}}}' -f url="$ISSUEURL"
```

The first reads an item node id (`PVTI_…`) and returns `data.node.project.{number,owner.login}`; the second reads the projects of an issue from its URL (`$ISSUEURL` set to the validated issue URL) and returns `data.resource.projectItems.nodes[].{id,project.{number,owner.login}}`. The node's `id` is the project item id: set `$ITEMID` for `item-edit --id` from the node of the chosen project (the `id` selection was added after that live read). `gh issue view --json projectItems` is not used here: it returns only `status` and `title`. Exactly one project → use it; none or several → ask. Under `--yes`, none → `Result: stopped`, `Stopped: 3: no project`, and several → `Result: stopped`, `Stopped: 3: several projects`; headless without `--yes` → `Stopped: 3: cannot interact` (SKILL.md No-ask rule).

## Discover fields

```text
gh project field-list <number> --owner <owner> --format json --limit 100
```

`--limit` defaults to 30 and there is no `--paginate` (CLI manual, field-list): a project can hold 50 fields, so always pass `--limit 100`. Each field gives id, name, type, and for single-select and iteration its option or iteration ids (JSON shape Unverified).

## List items

```text
gh project item-list <number> --owner <owner> --format json --limit 100
gh project item-list <number> --owner <owner> --format json --limit 100 --query "$WORDS"
```

- `--limit` defaults to 30, no `--paginate` (CLI manual, item-list); a first page is never the full set. Raise `--limit` up to the 500-item cap, else page with GraphQL below. A list that stopped early is `truncated` in the report.
- `--query` takes the Projects filter syntax (CLI manual, item-list); the exact operators are Unverified, so test a query on a known item before trusting a no-match for the duplicate check.
- Title match for duplicates: also run `gh issue list -R "$REPOOWNER/$REPO" --state open --search "$WORDS" --json number,title,url` (CLI manual, `gh issue list`). `$REPOOWNER` and `$REPO` are the repository the request names (its issue URL or `owner/repo`), never the project owner, which can be `@me`.

## Create and add

```text
gh project item-create <number> --owner <owner> --title "$TITLE" --body "$BODY" --format json
gh project item-add <number> --owner <owner> --url "$ISSUEURL" --format json
```

Read the new item's `.id` from the output (JSON shape Unverified). `item-create` makes a draft; `item-add` links an existing issue or pull request (CLI manual, item-create, item-add). A new item takes the project defaults; field values are a second step, one call per field.

## Edit fields

```text
gh project item-edit --id "$ITEMID" --project-id "$PROJECTID" --field-id "$FIELDID" --text "$VALUE"
gh project item-edit --id "$ITEMID" --project-id "$PROJECTID" --field-id "$FIELDID" --number "$FIELDNUM"
gh project item-edit --id "$ITEMID" --project-id "$PROJECTID" --field-id "$FIELDID" --date "$DATE"
gh project item-edit --id "$ITEMID" --project-id "$PROJECTID" --field-id "$FIELDID" --single-select-option-id "$OPTIONID"
gh project item-edit --id "$ITEMID" --project-id "$PROJECTID" --field-id "$FIELDID" --iteration-id "$ITERATIONID"
gh project item-edit --id "$ITEMID" --project-id "$PROJECTID" --field-id "$FIELDID" --clear
gh project item-edit --id "$DRAFTID" --title "$TITLE" --body "$BODY"
```

One field per call; the last form is for draft items only (CLI manual, item-edit). A value set through any flag is read back before the next field.

- `$DRAFTID` (a validated id, like `$ITEMID`) is the draft's own id (`content{... on DraftIssue{id}}` of the item, the id the draft mutation takes as `draftIssueId`, confirmed by schema), not the project item id. Whether `item-edit --title/--body` takes that same id is Unverified: confirm on one draft before writing.

## Issue-side edits

```text
gh issue edit "$ISSUE" -R "$REPOOWNER/$REPO" --title "$TITLE"
gh issue edit "$ISSUE" -R "$REPOOWNER/$REPO" --add-assignee "$LOGIN"
gh issue edit "$ISSUE" -R "$REPOOWNER/$REPO" --add-label "$LABEL"
gh issue edit "$ISSUE" -R "$REPOOWNER/$REPO" --type "$TYPE"
gh issue edit "$ISSUE" -R "$REPOOWNER/$REPO" --body-file "<file>"
```

| Name | Command | Purpose |
| --- | --- | --- |
| `scratch-dir` | `mktemp -d '<scratchpad>/cdk.XXXXXX'`, or `mktemp -d` when the session has no scratchpad or its path holds `'` or a newline | A new folder for this run's scratch files; `<file>` is a path inside it |

`$REPOOWNER/$REPO` is the item's `content.repository.nameWithOwner` or the issue URL, validated per conventions.md Preflight step 5 (owner `^[A-Za-z0-9-]+$`); never the project owner, which can be `@me`. `--type` and `--remove-type` exist per the CLI manual for `gh issue edit`; `--type` takes a name, so resolve id and name together from `GET /orgs/$REPOOWNER/issue-types` (quoted) (the issue's repository owner, not the project owner; API guide) and, just before `--type "$TYPE"`, confirm the chosen id still maps to that name. Issue body text goes through `--body-file`, never inline.

Converting a draft to an issue so it can take a type: GraphQL `convertProjectV2DraftIssueItemToIssue` is Unverified (not in the CLI, API, or SCHEMA sources read); when it is unavailable, ask the user to convert the draft in the web UI, or create the issue and add it with `item-add`, then ask about archiving the draft.

## Archive

```text
gh project item-archive <number> --owner <owner> --id "$ITEMID"
gh project item-archive <number> --owner <owner> --id "$ITEMID" --undo
```

Run only after the item's own confirmation, even with `--yes` (CLI manual, item-archive). `--undo` restores an archived item.

## Read back

```text
gh api graphql -f query='query($itemId:ID!){node(id:$itemId){... on ProjectV2Item{isArchived content{... on DraftIssue{title body assignees(first:10){nodes{login}}}} fieldValues(first:50){nodes{__typename ... on ProjectV2ItemFieldSingleSelectValue{name optionId field{... on ProjectV2FieldCommon{id name}}} ... on ProjectV2ItemFieldTextValue{text field{... on ProjectV2FieldCommon{id name}}} ... on ProjectV2ItemFieldNumberValue{number field{... on ProjectV2FieldCommon{id name}}} ... on ProjectV2ItemFieldDateValue{date field{... on ProjectV2FieldCommon{id name}}} ... on ProjectV2ItemFieldIterationValue{iterationId title field{... on ProjectV2FieldCommon{id name}}}}}}}}' -f itemId="$ITEMID"
gh issue view "$ISSUE" -R "$REPOOWNER/$REPO" --json title,body,assignees,labels,milestone,issueType
```

Read project fields and a draft's title, body, and assignees by item id with the node query (`$ITEMID` validated and quoted), because `item-list --limit 100` cannot reach an item past the first 100; read a linked issue's values with `gh issue view`. Compare each with the written value. The `gh api graphql` read-back is not pre-approved, so it may prompt.

## GraphQL

Cursor paging of items (schema; `first` is 1 to 100; node selections passed schema validation on 2026-12-29):

```text
gh api graphql -f query='query($id:ID!,$after:String){node(id:$id){... on ProjectV2{items(first:100,after:$after){pageInfo{hasNextPage endCursor} nodes{id content{... on DraftIssue{title} ... on Issue{title url} ... on PullRequest{title url}}}}}}}' -f id="$PROJECTID" -f after="$CURSOR"
```

Follow `endCursor` (opaque data, kept in the quoted `$CURSOR`) until `hasNextPage` is false or 500 items are read. A draft's assignees are set only through `updateProjectV2DraftIssue` (`assigneeIds`, confirmed by schema introspection on 2026-12-29; no live draft write has been run). Add-then-set is two calls: `addProjectV2ItemById` or `addProjectV2DraftIssue`, then `updateProjectV2ItemFieldValue` or `clearProjectV2ItemFieldValue` (schema). Limits: 5,000 points per hour, 500,000 nodes per query; mutations cost more through secondary limits (API guide).

## Refused

Never run `gh project item-delete`, `field-delete`, `delete`, `deleteProjectV2Item`, `deleteProjectV2Field`, `deleteProjectV2View`, or `deleteProject`. A request for one → say it is refused, offer archive for an item.
