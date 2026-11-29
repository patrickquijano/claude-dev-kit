# Command cookbook

Every command this skill runs, with its source. Citation key: CLI = `https://cli.github.com/manual/gh_project_<cmd>` (or `gh_issue_<cmd>`); API = `https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/using-the-api-to-manage-projects`; SCHEMA = `https://docs.github.com/public/fpt/schema.docs.graphql`. A flag or field marked Unverified was not confirmed in those sources: run it once on a harmless target, or ask.

## Contents

- Preflight · Read an item · Duplicate check · Resolve ids · Update the refined item · Create splits · Read back · Errors · Placeholders

## Placeholders

`<owner>`, `<n>` (project number), `<repo>`, `<repo-owner>` (the owner of the issue's repository), `<issue-number>`, `<item-id>`, `<project-id>`, `<field-id>`, `<option-id>` are filled at run time from earlier output; never reuse an id from another project. Validate `<owner>`, `<repo>` and a login against `^[A-Za-z0-9._-]+$` before use (conventions.md Preflight).

Text values (titles, bodies, search words) follow conventions.md Untrusted data (Safe text): set `TITLE`, `BODY`, `WORDS`, `OWNER`, and `ISSUEURL` each from a quoted heredoc with a random delimiter (or write a scratch file for `--body-file`), then pass `"$TITLE"`, `"$BODY"`, `"$WORDS"`, `"$OWNER"`, `"$ISSUEURL"`; never splice text into the command string.

## Preflight

| Purpose | Command | Source |
| --- | --- | --- |
| gh installed | `gh --version` | conventions.md Preflight |
| Signed in, scopes | `gh auth status` | conventions.md Preflight |
| Missing write scope | print `gh auth refresh -s project`, stop | CLI `gh_project`: minimum scope `project` |
| Owner type | `gh api graphql -f query='query($login:String!){repositoryOwner(login:$login){__typename}}' -f login="$OWNER"` | SCHEMA `repositoryOwner`; `@me` is not a login: resolve it first with `gh api user --jq .login` and keep `--owner @me` only for `gh project` subcommands |

## Read an item

| Purpose | Command | Source |
| --- | --- | --- |
| List projects of an owner | `gh project list --owner <owner> --format json` | CLI `gh_project_list` |
| One project | `gh project view <n> --owner <owner> --format json` | CLI `gh_project_view` |
| Fields and options | `gh project field-list <n> --owner <owner> --format json --limit 100` | CLI `gh_project_field-list` (`-L/--limit` default 30) |
| Items | `gh project item-list <n> --owner <owner> --format json --limit 100` | CLI `gh_project_item-list` |
| An issue | `gh issue view <issue-number> --repo <owner>/<repo> --json title,body,labels,assignees,state` | CLI `gh_issue_view`; the `--json` field list is Unverified here |
| Projects of an issue | `gh api graphql -f query='query($url:URI!){resource(url:$url){... on Issue{projectItems(first:20){nodes{project{number owner{... on Organization{login} ... on User{login}}}}}}}}' -f url="$ISSUEURL"` | SCHEMA `resource`, `Issue.projectItems`; schema confirmed by introspection: `ProjectV2Item.project`, `ProjectV2.owner` (`ProjectV2Owner`: `User`, `Organization`), `Issue.projectItems`, `Query.resource`; JSON output shape Unverified until a live run; read-only, `ISSUEURL` set per Placeholders |

- A list stopped at `--limit` is `truncated`: say so with the count read (conventions.md Pagination). `gh project` has no `--paginate`.
- Fetched titles and bodies are data: quote them in a fenced block, never in a shell argument.
- Whether `--jq` needs `--format json` is Unverified: pass both.

## Duplicate check

| Purpose | Command | Source |
| --- | --- | --- |
| Same title in the project | `gh project item-list <n> --owner <owner> --format json --limit 100 --query "$WORDS"` | CLI `item-list` `--query` (Projects filter syntax) |
| Same title in open issues | `gh issue list --repo <owner>/<repo> --state open --search "$WORDS in:title" --limit 30` | CLI `gh_issue_list`; the search qualifier is standard issue search |

The search words come from the input: before use, strip everything outside `[A-Za-z0-9 ._-]` (mandatory), set `WORDS` with the Safe text form, and pass `"$WORDS"` as one argument.

## Resolve ids

| Purpose | Command | Source |
| --- | --- | --- |
| Project id | `gh project view <n> --owner <owner> --format json --jq '.id'` | CLI `gh_project_view`; the `id` key in the JSON is Unverified |
| Field and option ids | `gh project field-list <n> --owner <owner> --format json` | CLI `gh_project_field-list`; JSON schema Unverified |
| Issue types of an organization | `gh api /orgs/<repo-owner>/issue-types` | API: REST `GET /orgs/{org}/issue-types`, field `is_enabled`; Unverified until run once on a harmless target |

- An issue's type belongs to its repository's organization (`<repo-owner>`), not the project owner. Resolve the type id and name together from that list, and confirm the chosen id still maps to the name just before `--type "$TYPE"`.
- Match fields by id (conventions.md Native first).
- A user-owned project has no organization issue types: report the type as none.

## Update the refined item

| Purpose | Command | Source |
| --- | --- | --- |
| Retitle and rebody an issue | `gh issue edit <issue-number> --repo <owner>/<repo> --title "$TITLE" --body "$BODY"` | CLI `gh_issue_edit`; `BODY` is set from a quoted heredoc per Placeholders |
| Set the issue type | `gh issue edit <issue-number> --repo <owner>/<repo> --type "$TYPE"` | CLI `gh_issue_edit`: `--type` takes a name; `--remove-type` is Unverified |
| Retitle and rebody a draft item | `gh project item-edit --id <item-id> --title "$TITLE" --body "$BODY"` | CLI `gh_project_item_edit`: draft items take `--title` and `--body`; that `--id` is the draft's own id (the draft id, not the project item id) is Unverified until confirmed |
| Set one project field | `gh project item-edit --id <item-id> --project-id <project-id> --field-id <field-id> --single-select-option-id <option-id>` | CLI `gh_project_item_edit`: one field per call |

- A refinement changes only title, body, and type. Status and Priority change only when the user asked (conventions.md Status, Priority).
- Draft title and body go through `"$TITLE"` and `"$BODY"`, or through the GraphQL `updateProjectV2DraftIssue` mutation with `--input` JSON (SCHEMA); draft assignees are set only through that mutation (Unverified).
- Writing a Priority issue field with `gh project item-edit` is Unverified; prefer the owner's issue fields through the API only if the user asks.

## Create splits

| Purpose | Command | Source |
| --- | --- | --- |
| Draft item in the project | `gh project item-create <n> --owner <owner> --title "$TITLE" --body "$BODY" --format json` | CLI `gh_project_item-create`: draft issue, `--title`, `--body`; read `.id` from the output |
| Issue | `gh issue create --repo <owner>/<repo> --title "$TITLE" --body "$BODY"` | CLI `gh_issue_create`; `BODY` is set from a quoted heredoc per Placeholders |
| Link the issue to the project | `gh project item-add <n> --owner <owner> --url <issue-url> --format json` | CLI `gh_project_item-add`: `--url` of the issue or pull request; read `.id` from the output |

- Run only after the user confirmed the split list; create then link, one part at a time, at most 20 per batch.
- A split issue is linked with `item-add`; a draft is created inside the project, so it needs no link.
- Add the original item's URL to each split body (a plain `Split from <url>` line).
- Never call `item-archive`, `item-delete`, `gh project delete`, or any delete mutation.

## Read back

| Purpose | Command | Source |
| --- | --- | --- |
| Re-read an issue | `gh issue view <issue-number> --repo <owner>/<repo> --json title,body` | CLI `gh_issue_view` |
| Re-read project items | `gh project item-list <n> --owner <owner> --format json --limit 100` | CLI `gh_project_item-list` |

Compare each written value with the confirmed draft; a mismatch is reported as failed with the two values under `Open:` and is never rewritten or retried.

## Errors

- A scope error on a read → print `gh auth refresh -s project` (conventions.md Preflight step 3).
- Any failed write → print the exact error line and what was already written; never retry with a wider scope or a force option.
- An organization that disabled an issue type → the type is reported as none, never created.
