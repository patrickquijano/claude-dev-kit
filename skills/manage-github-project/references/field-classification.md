# Field classification

Which project settings and field types `gh project` can set, which need GraphQL, which are read-only, and which the CLI does not support. Source keys: CLI = `https://cli.github.com/manual/gh_project_<cmd>`; API = `https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/using-the-api-to-manage-projects`; SCHEMA = `https://docs.github.com/public/fpt/schema.docs.graphql`. A row marked Unverified is stated as unverified in the preview and the report; never assume it.

## Project settings

| Setting | Class | Command | Source |
| --- | --- | --- | --- |
| Create a project (title, owner) | gh project | `gh project create --title <t> --owner <o>` | CLI `gh_project_create` |
| Title | gh project | `gh project edit --title` | CLI `gh_project_edit` |
| Description (short) | gh project | `gh project edit --description` | CLI `gh_project_edit` |
| Readme | gh project | `gh project edit --readme` | CLI `gh_project_edit` |
| Visibility (public or private) | gh project | `gh project edit --visibility` (PUBLIC needs its own confirmation, SKILL.md Rules) | CLI `gh_project_edit` |
| Link a repository | gh project | `gh project link --repo <o/r>` | CLI `gh_project_link` |
| Delete or close a project | Not allowed | never run | conventions.md Safety |

## Field types

| Field type | Class | Command | Source |
| --- | --- | --- | --- |
| TEXT | gh project | `gh project field-create --data-type TEXT` | CLI `gh_project_field-create` |
| NUMBER | gh project | `gh project field-create --data-type NUMBER` | CLI `gh_project_field-create` |
| DATE | gh project | `gh project field-create --data-type DATE` | CLI `gh_project_field-create` |
| SINGLE_SELECT (create) | gh project | `gh project field-create --data-type SINGLE_SELECT --single-select-options a,b` | CLI `gh_project_field-create` |
| SINGLE_SELECT (add or rename an option) | GraphQL only | `updateProjectV2Field` replaces the whole option list | SCHEMA |
| ITERATION (create) | GraphQL only | `createProjectV2Field` with an iteration data type; the CLI lists no ITERATION | CLI `gh_project_field-create`, SCHEMA |
| ITERATION (change iterations) | GraphQL only | `updateProjectV2Field` with `iterationConfiguration` | SCHEMA |
| Option color and description | GraphQL only | option input `color` and `description` | SCHEMA |
| Delete a field | Not allowed | never run `gh project field-delete` or a delete mutation | conventions.md Safety |

## Built-in and read-only fields

| Field | Class | Note | Source |
| --- | --- | --- | --- |
| Title, Assignees, Labels, Milestone, Repository, Reviewers, Linked pull requests, Issue type | Read-only here | Set on the issue or pull request itself; `item-edit` cannot set them | CLI `gh_project_item-edit` |
| Status | Single-select | Built in; add or rename its options like any single-select; option names differ per project | conventions.md Status |
| Issue fields (Priority, Effort, Start date, Target date) | Owner level | Defined for the owner, not created per project; count toward the 50-field cap; propose using one instead of a duplicate custom field | conventions.md Native first |
| Field count | Limit | At most 50 fields per project | conventions.md Native first |

## Views

| Change | Class | Command | Source |
| --- | --- | --- | --- |
| Create a view (name, layout, visible fields) | GraphQL only | `createProjectV2View` with `configuration { visibleFieldIds }` | SCHEMA |
| Update name, layout, filter, visible fields | GraphQL only | `updateProjectV2View` | SCHEMA |
| Full layout enum | Unverified | Only BOARD_LAYOUT and ROADMAP_LAYOUT were seen; read the schema before use | SCHEMA |
| Group-by and sort-by | Unverified | Not found in the view inputs that were read; never set | SCHEMA |
| Delete a view | Not allowed | never run `deleteProjectV2View` | conventions.md Safety |
| Open a view in the browser | gh project | `gh project view --web` | CLI `gh_project_view` |

## Scopes and tokens

| Item                                            | Status                                                 | Source |
| ----------------------------------------------- | ------------------------------------------------------ | ------ |
| Mutations need the `project` scope              | Documented                                             | API    |
| GraphQL queries accept `read:project`           | Documented for the API                                 | API    |
| `gh project` with `read:project` alone          | Unverified: on a scope failure print the `project` fix | CLI    |
| Fine-grained token support for Projects GraphQL | Unverified                                             | API    |
