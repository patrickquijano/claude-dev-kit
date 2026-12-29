# Resolve

Steps 1–2 of `SKILL.md`. Any failure → print the exact error line and stop.

## Pre-flight

Run in order:

1. `origin` (Context → Origin) parsed per `gitlab-mapping.md`; host `github.com` or unparsable → `Stopped: 1: no GitLab remote` ("this skill reviews GitLab MRs only").
2. The MCP host check (`gitlab-mapping.md`), then `auth-status`, which must succeed even when that check passes, because `review-threads` has no MCP route; else `Stopped: 1: glab auth required`, and tell the user to run `glab auth login --hostname <host>`. `Tool:` records `glab` or `mcp+glab`.
3. `self` → Self (username of the reviewer).
4. Scratch = the session scratchpad directory plus `review-<iid>`; created by the first Write.

## Resolve

- A URL argument `https://<host>/<path>/-/merge_requests/<iid>` → use its host, project path, and IID (drop the port; it may differ from the working directory). They reach shell commands, so the host may hold only letters, digits, `.`, `-`, the path only letters, digits, `_`, `.`, `-`, `/`, and the IID only digits; anything else → `Result: stopped`, `Stopped: 2: unreadable MR URL`. A URL host that differs from `origin`'s redoes the MCP host check and `auth-status` for the URL's host before `mr-view`; a failed MCP host check only means `glab` for this host, and `auth-status` failing → `Result: stopped`, `Stopped: 2: glab auth required`. `self` is run again for that host, because Self can differ between hosts. Then run `mr-view`.
- An IID argument (strip `!`) → `mr-view` in the working directory's project.
- No argument → `mr-for-branch` with Context → Branch. Detached or `<none>` branch, or no open MR for it → `Result: nothing-to-do`.
- Never fall back to another MR, a list, or a guess; an argument that is neither a URL nor an IID → stop.

## State rules

- `merged`, `closed`, or `locked` → `Result: stopped`, `Stopped: 2: MR is <state>`; post nothing.
- `draft` true → continue; the verdict is never `APPROVE`: `COMMENT`, or `REQUEST_CHANGES` when the rules require it (`analyze.md` `## Verdict`).
- Keep: host, project path, IID, URL, title, author username, head SHA (the full 40 characters: `diff_refs.head_sha`), `diff_refs.base_sha` and `diff_refs.start_sha`, target and source branch, and whether the source project differs from the target project. A fork MR is read-only and reviewed the same way, since nothing is checked out.

## Author stop

Right after the state rules, compare the author username with Self (ignoring case). The same person → `Result: stopped`, `Stopped: 2: you are the MR author`; read no discussion, spawn nothing, post nothing. An author or Self that is empty or unreadable → `Stopped: 2: cannot tell the MR author from the reviewer`. The reviewer must not be the author: GitLab may allow an author to approve, but this skill never does. `Next:` says that another person must review the MR, and names `/cdk:review-code-changes` for the author's local changes and `/cdk:address-gitlab-merge-request-review` for its open discussions. Neither is invoked.
