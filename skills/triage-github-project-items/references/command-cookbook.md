# Command cookbook

The `gh` and GraphQL calls this skill uses. Run each by name; pass every untrusted value as a quoted variable per conventions.md Untrusted data Safe text, never inline in the command string. A label `Unverified` means the source does not confirm it: try it once, and on failure report the exact error line.

## Contents

- Variables · Sources · Resolve ids · List untriaged items · Set one field · Assignees and labels · Drafts · Read back · Limits

## Variables

- `"$OWNER"`, `"$REPO"`, `"$LOGIN"`, `"$LABEL"` in the examples below are shell variables. Set each from a single-quoted heredoc with a random delimiter (for example `LABEL=$(cat <<'EOF_k3v9x2'` ... `EOF_k3v9x2` `)`), per conventions.md Safe text, then pass `"$VAR"`.
- Validate before use: `$OWNER` against `^(@me|[A-Za-z0-9-]+)$` (for `--repo` and `gh api` paths resolve `@me` to a login first, per conventions.md Preflight step 4), `$REPO` and `$LOGIN` against `^[A-Za-z0-9._-]+$`; a mismatch → `Stopped: 1: invalid owner` (or repository, login). `$LABEL` is taken only from an exact match in the repository's fetched label list: `gh label list --repo "$OWNER/$REPO" --limit 100 --json name` (source: CLI manual `gh_label_list`).

## Sources

- CLI manual: `https://cli.github.com/manual/gh_project_<subcommand>` (for example `gh_project_item-list`, `gh_project_item-edit`, `gh_project_field-list`).
- Projects API guide: `https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/using-the-api-to-manage-projects`.
- GraphQL schema: `https://docs.github.com/public/fpt/schema.docs.graphql`.

## Resolve ids

```text
gh project view <number> --owner <owner> --format json
gh project field-list <number> --owner <owner> --limit 100 --format json
```

- The first call returns the project id; the second returns each field id and, for single-select fields, each option id. Source: CLI manual `gh_project_view`, `gh_project_field-list`.
- `field-list` takes `--limit` (default 30) and has no `--paginate`; a project holds at most 50 fields, so `--limit 100` reads them all.
- The JSON key names in the output are Unverified: read one result before writing a `--jq` filter.
- Owner type: the `repositoryOwner` query in conventions.md Preflight.

## List untriaged items

```text
gh project item-list <number> --owner <owner> --limit 100 --format json --query "no:status"
gh project item-list <number> --owner <owner> --limit 100 --format json --query "no:priority"
```

- `item-list` takes `--query` (Projects filter syntax) and `-L/--limit`; source: CLI manual `gh_project_item-list`. Whether `no:<field>` works for the Status and Priority fields is Unverified; when the query errors or returns everything, list without `--query` and filter the JSON by empty field value.
- A union of the two lists is the untriaged set; dedupe by item id.
- `--limit` is a cap, not a cursor: the CLI has no `--paginate`. When the count returned equals the limit, the list may be cut off: use the GraphQL form below with cursors, up to the 500-item cap in conventions.md Pagination, and state `truncated` if it stops early.

GraphQL with cursors (read scope; source: Projects API guide and schema):

```text
gh api graphql -f query='query($id:ID!,$after:String){node(id:$id){... on ProjectV2{items(first:100,after:$after){pageInfo{hasNextPage endCursor} nodes{id content{__typename ... on Issue{number title url state repository{nameWithOwner} assignees(first:10){nodes{login}}} ... on DraftIssue{id title}} fieldValues(first:20){nodes{__typename ... on ProjectV2ItemFieldSingleSelectValue{name optionId field{... on ProjectV2FieldCommon{id name}}}}}}}}}}' -f id=<project-id> -f after=<cursor>
```

- Omit `-f after` on the first page; pass `endCursor` for each next page until `hasNextPage` is false. `first` accepts 1 to 100.
- The exact payload sub-selections for issue-field values (Priority as an issue field) are Unverified; read one item first, and when the Priority value is absent from `fieldValues`, read it per issue through `GET /repos/{owner}/{repo}/issues/{number}/issue-field-values`. Source: issue fields REST reference, Unverified for this use.

## Set one field

```text
gh project item-edit --id <item-id> --project-id <project-id> --field-id <field-id> --single-select-option-id <option-id>
```

- One field per call; `item-edit` also takes `--text`, `--number`, `--date`, `--iteration-id`, and `--clear`. Source: CLI manual `gh_project_item-edit`.
- Use this for the built-in Status field and for a project single-select Priority.
- Priority as an owner issue field: whether `item-edit` can write an issue field is Unverified. Fallback is the GraphQL mutation `createIssueFieldValue` (source: schema; input shape Unverified), or the REST issue-field-values endpoint above. When neither works, report the field as failed with the exact error line; never add a duplicate project field.
- GraphQL equivalent for project fields: `updateProjectV2ItemFieldValue(projectId, itemId, fieldId, value{singleSelectOptionId})`. Source: schema.
- Never call `deleteProjectV2Item`, `gh project item-delete`, or `gh project item-archive`.

## Assignees and labels

```text
gh issue edit <number> --repo "$OWNER/$REPO" --add-assignee "$LOGIN"
gh issue edit <number> --repo "$OWNER/$REPO" --add-label "$LABEL"
```

- `item-edit` cannot set assignees, labels, issue type, milestone, or repository. Source: CLI manual `gh_project_item-edit`.
- `gh issue edit` takes `--add-assignee`, `--add-label`, `--type`, and `--remove-type`; source: CLI manual `gh_issue_edit`. Use one flag per call to keep one change per call.
- Assignable users: the repository's assignable users; read them with `gh api "repos/$OWNER/$REPO/assignees"` (Unverified for this skill; the endpoint is the REST list of assignable users).

## Drafts

- A draft item has no repository, so `gh issue edit` cannot reach it. Setting assignees on a draft goes through the GraphQL mutation `updateProjectV2DraftIssue(input:{draftIssueId, assigneeIds})`. Source: schema; the input field names and whether a draft can carry assignees at all are Unverified, and this mutation is the only route.
- Unverified: `draftIssueId` is the draft's own id (`content{... on DraftIssue{id}}` of the item, the same id `item-edit --title/--body` and the draft mutation take), not the item id; confirm on one draft before writing.
- A draft cannot carry labels or an issue type: propose converting it to an issue only as an `Open:` note, never do it unasked.

## Read back

```text
gh project item-list <number> --owner <owner> --limit 100 --format json
gh issue view <number> --repo "$OWNER/$REPO" --json assignees,labels
```

- After each write, read the value again and compare it with what was written; a mismatch is reported as failed. For a batch, one `item-list` read after the batch covers the project fields; read each issue once for assignees and labels.

## Limits

- GraphQL limits: `first` 1 to 100, 500,000 nodes per call, 5,000 points per hour, with secondary limits for bursts of mutations. Source: Projects API guide and GitHub GraphQL limits; a throttled call is reported with its error line, never retried in a loop.
- Scopes: `read:project` for queries and `project` for mutations; whether `gh project` accepts `read:project` alone is Unverified.
