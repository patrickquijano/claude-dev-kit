# Command cookbook

Run these by name; substitute the placeholders. Pass untrusted text (titles, bodies, field values, search words, labels, logins, types) per conventions.md Untrusted data Safe text: set a variable from a single-quoted heredoc with a random delimiter, then pass `"$VAR"`, never inline.

```text
TITLE=$(cat <<'EOF_x7q2k9'
<text>
EOF_x7q2k9
)
```

Variables: `$OWNER`, `$TITLE`, `$BODY`, `$VALUE`, `$LOGIN`, `$LABEL`, `$TYPE`, `$WORDS`. `<owner>`, `<repo>`, `<number>`, and urls are validated per conventions.md Preflight step 5 and quoted. `$WORDS` (search words) is stripped to `[A-Za-z0-9 ._-]` before use, always. `$LABEL` comes only from an exact match in the repository's fetched label list. Sources: CLI manual `https://cli.github.com/manual/gh_project_<command>` per command; API guide `https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/using-the-api-to-manage-projects`; GraphQL schema `https://docs.github.com/public/fpt/schema.docs.graphql`. JSON output shapes are Unverified: read a result once before writing a `--jq` path against it.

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
gh api graphql -f query='query($id:ID!){node(id:$id){... on ProjectV2Item{project{number owner{... on User{login} ... on Organization{login}}}}}}' -f id=<item-node-id>
gh api graphql -f query='query($url:URI!){resource(url:$url){... on Issue{projectItems(first:20){nodes{project{number owner{... on Organization{login} ... on User{login}}}}}}}}' -f url="$ISSUEURL"
```

The first reads an item node id (`PVTI_…`) and returns `data.node.project.{number,owner.login}`; the second reads the projects of an issue from its URL (`ISSUEURL` set to the issue URL) and returns `data.resource.projectItems.nodes[].project.{number,owner.login}`. `gh issue view --json projectItems` is not used here: it returns only `status` and `title`. Exactly one project → use it; none or several → ask, and under `--yes` stop with `Stopped: 3: no project`.

## Discover fields

```text
gh project field-list <number> --owner <owner> --format json --limit 100
```

`--limit` defaults to 30 and there is no `--paginate` (CLI manual, field-list): a project can hold 50 fields, so always pass `--limit 100`. Each field gives id, name, type, and for single-select and iteration its option or iteration ids (JSON shape Unverified).

## List items

```text
gh project item-list <number> --owner <owner> --format json --limit 100
gh project item-list <number> --owner <owner> --format json --limit 100 --query "is:open $WORDS"
```

- `--limit` defaults to 30, no `--paginate` (CLI manual, item-list); a first page is never the full set. Raise `--limit` up to the 500-item cap, else page with GraphQL below. A list that stopped early is `truncated` in the report.
- `--query` takes the Projects filter syntax (CLI manual, item-list); the exact operators are Unverified, so test a query on a known item before trusting a no-match for the duplicate check.
- Title match for duplicates: also run `gh issue list -R <owner>/<repo> --state open --search "$WORDS" --json number,title,url` (CLI manual, `gh issue list`).

## Create and add

```text
gh project item-create <number> --owner <owner> --title "$TITLE" --body "$BODY" --format json
gh project item-add <number> --owner <owner> --url <issue-or-pr-url> --format json
```

Read the new item's `.id` from the output (JSON shape Unverified). `item-create` makes a draft; `item-add` links an existing issue or pull request (CLI manual, item-create, item-add). A new item takes the project defaults; field values are a second step, one call per field.

## Edit fields

```text
gh project item-edit --id <item-id> --project-id <project-id> --field-id <field-id> --text "$VALUE"
gh project item-edit --id <item-id> --project-id <project-id> --field-id <field-id> --number <n>
gh project item-edit --id <item-id> --project-id <project-id> --field-id <field-id> --date <YYYY-MM-DD>
gh project item-edit --id <item-id> --project-id <project-id> --field-id <field-id> --single-select-option-id <option-id>
gh project item-edit --id <item-id> --project-id <project-id> --field-id <field-id> --iteration-id <iteration-id>
gh project item-edit --id <item-id> --project-id <project-id> --field-id <field-id> --clear
gh project item-edit --id <draft-item-id> --title "$TITLE" --body "$BODY"
```

One field per call; the last form is for draft items only (CLI manual, item-edit). A value set through any flag is read back before the next field.

- Unverified: `<draft-item-id>` is the draft's own id (`content{... on DraftIssue{id}}` of the item, the same id `item-edit --title/--body` and the draft mutation take), not the project item id; confirm on one draft before writing.

## Issue-side edits

```text
gh issue edit <n> -R <owner>/<repo> --add-assignee "$LOGIN"
gh issue edit <n> -R <owner>/<repo> --add-label "$LABEL"
gh issue edit <n> -R <owner>/<repo> --type "$TYPE"
gh issue edit <n> -R <owner>/<repo> --body-file <scratch-file>
```

`--type` and `--remove-type` exist per the CLI manual for `gh issue edit`; `--type` takes a name, so resolve id and name together from `GET /orgs/<repo-owner>/issue-types` (the issue's repository owner, not the project owner; API guide) and, just before `--type "$TYPE"`, confirm the chosen id still maps to that name. Issue body text goes through `--body-file`, never inline.

Converting a draft to an issue so it can take a type: GraphQL `convertProjectV2DraftIssueItemToIssue` is Unverified (not in the CLI, API, or SCHEMA sources read); when it is unavailable, ask the user to convert the draft in the web UI, or create the issue and add it with `item-add`, then ask about archiving the draft.

## Archive

```text
gh project item-archive <number> --owner <owner> --id <item-id>
gh project item-archive <number> --owner <owner> --id <item-id> --undo
```

Run only after the item's own confirmation, even with `--yes` (CLI manual, item-archive). `--undo` restores an archived item.

## Read back

```text
gh project item-list <number> --owner <owner> --format json --limit 100
```

Find the item by id and compare the written value. For a long list, use the paged GraphQL read below.

## GraphQL

Cursor paging of items (schema; `first` is 1 to 100; node selections are Unverified, confirm against the schema):

```text
gh api graphql -f query='query($id:ID!,$after:String){node(id:$id){... on ProjectV2{items(first:100,after:$after){pageInfo{hasNextPage endCursor} nodes{id content{... on DraftIssue{title} ... on Issue{title url} ... on PullRequest{title url}}}}}}}' -f id=<project-id> -f after=<cursor>
```

Follow `endCursor` until `hasNextPage` is false or 500 items are read. A draft's assignees are set only through `updateProjectV2DraftIssue` (Unverified). Add-then-set is two calls: `addProjectV2ItemById` or `addProjectV2DraftIssue`, then `updateProjectV2ItemFieldValue` or `clearProjectV2ItemFieldValue` (schema). Limits: 5,000 points per hour, 500,000 nodes per query; mutations cost more through secondary limits (API guide).

## Refused

Never run `gh project item-delete`, `field-delete`, `delete`, `deleteProjectV2Item`, `deleteProjectV2Field`, `deleteProjectV2View`, or `deleteProject`. A request for one → say it is refused, offer archive for an item.
