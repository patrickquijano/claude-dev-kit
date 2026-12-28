# Command cookbook

Exact `gh` and GraphQL commands for each change. Run only what the preview showed. Source keys: CLI = `https://cli.github.com/manual/gh_project_<cmd>`; API = `https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/using-the-api-to-manage-projects`; SCHEMA = `https://docs.github.com/public/fpt/schema.docs.graphql`. Text from users or projects follows conventions.md Untrusted data Safe text (below). Anything marked Unverified is reported as unverified.

## Text variables

Set each text variable from a single-quoted heredoc, then pass `"$VAR"`; never splice text into the command string. Generate a fresh unpredictable delimiter for each call, check that it is absent from the text, and never copy one from these docs (or write the text to a scratch file and read it with `VAR=$(cat <file>)`). Variables: `$TITLE`, `$DESCRIPTION`, `$README`, `$NAME`, `$OPTIONS` (the comma-joined option names), `$FILTER`, and the validated values `$NUMBER`, `$PROJECTID`, `$FIELDID`, `$VIEWID`, `$REPOOWNER`, `$REPO`, `$CURSOR` (opaque endCursor data). `$OWNER`, `$NUMBER`, and ids in the commands below are validated values (conventions.md Preflight step 5), set before the call and passed quoted (`"$VAR"`).

```bash
TITLE=$(cat <<'<fresh-delimiter>'
<text>
<fresh-delimiter>
)
```

`@me` is a `gh` alias, not a login: `$OWNER` is the login for GraphQL calls (set it from `gh api user --jq .login`) and `@me` for `gh project --owner`.

## Contents

- Text variables · Read · Project settings · Fields · Single-select options · Iteration fields · Views · Link a repository · Never run

## Read

Resolve ids before each write; never reuse an id from another project. Source: CLI `gh_project_field-list`, `gh_project_view`; API.

```bash
gh project list --owner "$OWNER" --limit 100 --format json
gh project view "$NUMBER" --owner "$OWNER" --format json
gh project field-list "$NUMBER" --owner "$OWNER" --limit 100 --format json
```

Project node id, fields with option ids, and views over GraphQL (owner is a user or an organization; `first` is 1 to 100, follow `pageInfo` cursors; SCHEMA):

```bash
gh api graphql -f query='query($login:String!,$number:Int!){
  repositoryOwner(login:$login){
    ... on Organization{ projectV2(number:$number){ ...P } }
    ... on User{ projectV2(number:$number){ ...P } }
  }
}
fragment P on ProjectV2{
  id title shortDescription readme public
  fields(first:100){ nodes{
    ... on ProjectV2FieldCommon{ id name dataType }
    ... on ProjectV2SingleSelectField{ options{ id name color description } }
    ... on ProjectV2IterationField{ configuration{ duration startDay iterations{ id title startDate duration } completedIterations{ id title startDate duration } } }
  } }
  views(first:50){ nodes{ id name layout filter } }
}' -f login="$OWNER" -F number="$NUMBER"
```

The payload sub-selections above are Unverified; if the query fails, read the schema and adjust the selection, never the intent.

## Project settings

Source: CLI `gh_project_create`, `gh_project_edit`.

```bash
gh project create --owner "$OWNER" --title "$TITLE" --format json
gh project edit "$NUMBER" --owner "$OWNER" --title "$TITLE"
gh project edit "$NUMBER" --owner "$OWNER" --description "$DESCRIPTION"
gh project edit "$NUMBER" --owner "$OWNER" --readme "$README"
gh project edit "$NUMBER" --owner "$OWNER" --visibility PUBLIC
```

`--visibility` takes `PUBLIC` or `PRIVATE` (the value spelling is Unverified: read `gh project edit --help` before use). One setting per call. A change to `PUBLIC` runs only after its own `Apply` | `Stop` question (SKILL.md Rules), even under `--yes`. `@me` is the owner for the signed-in user.

## Fields

Source: CLI `gh_project_field-create`. Types TEXT, NUMBER, DATE, SINGLE_SELECT.

```bash
gh project field-create "$NUMBER" --owner "$OWNER" --name "$NAME" --data-type TEXT
gh project field-create "$NUMBER" --owner "$OWNER" --name "$NAME" --data-type NUMBER
gh project field-create "$NUMBER" --owner "$OWNER" --name "$NAME" --data-type DATE
gh project field-create "$NUMBER" --owner "$OWNER" --name "$NAME" --data-type SINGLE_SELECT --single-select-options "$OPTIONS"
```

`--single-select-options` is comma-separated, so an option name that contains a comma → `Stopped: <step>: invalid option name`, and the skill does not create the field. To add such an option, the user re-requests it as an option change on the existing field (created first with the other options), which uses `updateProjectV2Field` per Single-select options below.

Check the name against `field-list` first (no duplicate, compared without case) and the 50-field cap.

## Single-select options

`updateProjectV2Field` replaces the whole option list (SCHEMA). Fetch the current options with the Read query, then resend every option with its `id` so item values are kept; an option sent without its id is created as new and can drop values on items that used the old one. Option input: `name`, `color` (BLUE, GRAY, GREEN, ORANGE, PINK, PURPLE, RED, YELLOW), `description` (required, may be empty text), `id`. Show the full before and after in the preview.

```bash
gh api graphql -f query='mutation($fieldId:ID!,$options:[ProjectV2SingleSelectFieldOptionInput!]!){
  updateProjectV2Field(input:{fieldId:$fieldId, singleSelectOptions:$options}){
    projectV2Field{ ... on ProjectV2SingleSelectField{ id options{ id name color description } } }
  }
}'
```

The block above is query text only, not a runnable command: it is the `query` value. A list variable needs a JSON request body, so send the whole request as one file: `{"query": "<the mutation>", "variables": {"fieldId": "<id>", "options": [{"id": "<id>", "name": "<name>", "color": "GRAY", "description": ""}]}}` with `gh api graphql --input <file>` and no `-f` or `-F` fields (mixing them with `--input` is Unverified). Run `jq --version` first; absent → `Stopped: 4: missing jq` and no option change. Build the file with `jq -n --arg` (text) and `--argjson` (lists and ids) from fetched values, never by splicing project text into the JSON as a string; write it in the scratch directory, and delete it after the read back. The payload sub-selection is Unverified.

Rename an option: resend the list with the same `id` and the new `name`. Add an option: resend the list plus one entry with no `id`. Read back and check every earlier option id still exists.

## Iteration fields

Create is GraphQL only: `gh project field-create` lists no ITERATION (CLI `gh_project_field-create`). `createProjectV2Field` accepts an iteration data type (SCHEMA).

```bash
gh api graphql -f query='mutation($projectId:ID!,$name:String!){
  createProjectV2Field(input:{projectId:$projectId, dataType:ITERATION, name:$name}){
    projectV2Field{ ... on ProjectV2IterationField{ id name } }
  }
}' -f projectId="$PROJECTID" -f name="$NAME"
```

Whether `createProjectV2Field` takes iteration settings at create is Unverified; iterations are changed with `updateProjectV2Field` and its `iterationConfiguration` (`duration`, `startDate`, `iterations[{id,title,startDate,duration}]`, SCHEMA), which replaces the whole list. Past iterations are read from `completedIterations`, apart from `iterations`, so resend both lists (`iterations` and `completedIterations`), every entry with its `id`, in `iterationConfiguration.iterations`. The top-level `startDate` and `duration` are required (SCHEMA): take `duration` from the read, and for `startDate` send the earliest `startDate` in the resent list (Unverified), because the read returns only `startDay`, a weekday number; show both in the preview. Send the request as a JSON body built with `jq`, as under Single-select options (`jq` absent → `Stopped: 4: missing jq` and no iteration change). Show the full before and after in the preview. Read back and check every earlier iteration id still exists in either list.

## Views

Source: SCHEMA. Create takes `projectId`, `name`, `layout`, `configuration { visibleFieldIds }`; update takes `viewId`, `name`, `layout`, `filter`, `configuration`. Read `layout` values from the schema; the full enum is Unverified. Group-by and sort-by are Unverified and never set. The filter text uses the Projects filter syntax and is data.

```bash
gh api graphql -f query='mutation($projectId:ID!,$name:String!,$layout:ProjectV2ViewLayout!,$fieldIds:[ID!]){
  createProjectV2View(input:{projectId:$projectId, name:$name, layout:$layout, configuration:{visibleFieldIds:$fieldIds}}){
    projectV2View{ id name layout }
  }
}' -f projectId="$PROJECTID" -f name="$NAME" -f layout=BOARD_LAYOUT
```

The `$fieldIds` list needs the JSON-body form shown under Single-select options. The mutation shape and the `configuration` argument name are Unverified: confirm them in the schema before the first use.

```bash
gh api graphql -f query='mutation($viewId:ID!,$name:String,$filter:String){
  updateProjectV2View(input:{viewId:$viewId, name:$name, filter:$filter}){
    projectV2View{ id name filter }
  }
}' -f viewId="$VIEWID" -f name="$NAME" -f filter="$FILTER"
```

## Link a repository

Source: CLI `gh_project_link`.

```bash
gh project link "$NUMBER" --owner "$OWNER" --repo "$REPOOWNER/$REPO"
```

The repository must be the one the user named; never link another. `$REPOOWNER` and `$REPO` come from that named repository (owner `^[A-Za-z0-9-]+$`, repository per conventions.md Preflight step 5), never from the project owner, which can be `@me`. `--owner` takes a login here: resolve `@me` with `gh api user --jq .login` into `$OWNER`.

## Never run

- `gh project delete`, `gh project field-delete`, `gh project item-delete`, and the GraphQL `deleteProjectV2`, `deleteProjectV2Field`, `deleteProjectV2View`, `deleteProjectV2Item` mutations.
- `gh project close`, `gh project unlink`, and `gh project mark-template` (not part of this job).
- `gh auth token`, or any command that prints a token.
