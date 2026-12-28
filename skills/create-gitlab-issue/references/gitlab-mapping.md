# GitLab mapping

## Terms

| GitHub             | GitLab                                         |
| ------------------ | ---------------------------------------------- |
| Issue number       | IID (per project, not a global id), `#<iid>`   |
| `owner/repo`       | Project path `group[/subgroup...]/project`     |
| Issue template dir | `.gitlab/issue_templates/*.md`, no frontmatter |
| Issue type         | Work item type (`Issue`, `Incident`, ...)      |
| Labels             | Labels, written `~name` in quick actions       |

## Remote → host and project path

Read `origin` with `origin`, then strip a trailing `.git`:

- `git@<host>:<path>` → host `<host>`, path `<path>`.
- `ssh://[user@]<host>[:<port>]/<path>` → host `<host>`, path `<path>` (drop the port).
- `https://[user@]<host>[:<port>]/<path>` → host `<host>`, path `<path>`.
- The path keeps every group and subgroup (`a/b/c`); `<url>` = `https://<host>/<path>`; `<enc>` = the path URL-encoded (`a%2Fb%2Fc`).
- An input issue URL `https://<host>[:<port>]/<path>/-/issues/<iid>` (or `/-/work_items/<iid>`) replaces `origin`'s host and path (drop the port). Because both reach shell commands, the host may hold only letters, digits, `.`, `-`, the path only letters, digits, `_`, `.`, `-`, `/`, and the IID only digits; anything else → `Stopped: 2: unreadable issue URL`. `default-branch` reads `origin`, so for another project `<default>` = `HEAD`.
- Host `github.com`, or an unparsable remote → `Stopped: 1: no GitLab remote`. Any other host counts as GitLab when MCP or `glab` authenticates against it.

## MCP host check

Call `get_project` with the project path. Use MCP only when it succeeds and the host of its `web_url` equals the remote host; a different host or a failure → use `glab` with `--hostname <host>` (or `-R <url>`).

## 403 / 404 fix

- 403 → the token lacks access or the `api` scope: run `glab auth login --hostname <host>` with a token that has the `api` scope, or reconnect the GitLab MCP.
- 404 → the project path or IID is wrong, or the account cannot see the project: re-check `origin` and the input, then confirm membership.
- A 404 from the `template-lookup` directory listing is not an error: the project has no templates → use the bundled set.
- Report the fix in `Stopped: <step>: <reason>`; never print a token.
