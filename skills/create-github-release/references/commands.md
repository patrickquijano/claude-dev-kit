# Commands

`<owner>`, `<repo>`, `<tag>`, `<default>`, `<base>`, `<ref>`, `<id>`, `<scratch>` are literal values from Input and earlier steps. A tag must match `[A-Za-z0-9._/-]` and not start with `-` before it enters a command. Notes, titles, and bodies never go inline in a shell argument: write them to a file under `<scratch>` (from `scratch-dir`) and pass `--notes-file`. The title is the checked tag. `—` = no `gh` fallback needed.

| Name | Command | Purpose |
| --- | --- | --- |
| `gh-version` | `gh --version` | `gh` present; missing → use `gh-api-fallback.md` |
| `auth` | `gh auth status` | Must succeed, else tell the user to run `gh auth login` |
| `help-create` | `gh release create --help` | Confirm `--title`, `--notes-file`, `--draft`, `--prerelease`, `--verify-tag` |
| `help-edit` | `gh release edit --help` | Confirm `--title`, `--notes-file`, `--draft`, `--prerelease`, `--verify-tag` |
| `origin` | `git remote get-url origin` | Owner and repo of the working directory; none or several remotes → ask |
| `repo-view` | `gh repo view <owner>/<repo> --json defaultBranchRef,viewerPermission` | `<default>` is `defaultBranchRef.name`; `viewerPermission` below `WRITE` → stop |
| `scratch-dir` | `mktemp -d` | The scratch directory for notes and bodies |
| `tags` | `git ls-remote --tags origin` | Remote tags: take the names after `refs/tags/`, drop `^{}` lines; keep each `refs/tags/<tag>` line's sha as the remote tag object id |
| `tag-local-sha` | `git rev-parse refs/tags/<tag>` | Read-only: the local tag object id, compared with the remote one from `tags`; exits non-zero when the tag is not fetched locally → `Stopped: 8: tag not fetched locally`; a difference → `Stopped: 8: tag differs from origin` |
| `tag-verify` | `git tag -v <tag>` | Read-only: verifies the local tag object only, run after `tag-local-sha`: exits non-zero for a lightweight or unsigned tag → `Stopped: 8: tag missing` |
| `releases` | `gh release list --repo <owner>/<repo> --limit 30 --json tagName,name,isDraft,isPrerelease,isLatest,isImmutable` | Latest release, drafts, and whether a tag already has a release |
| `release-view` | `gh release view <tag> --repo <owner>/<repo> --json tagName,name,body,isDraft,isPrerelease,isImmutable,url,assets,databaseId` | Current state of one release; `assets` counts pending uploads; exit 1 → no release for the tag |
| `compare` | `node ${CLAUDE_SKILL_DIR}/scripts/gh-get.mjs 'repos/<owner>/<repo>/compare/<base>...<default>'` | Read-only GET: commits and ahead count since the latest release tag |
| `prs` | `gh pr list --repo <owner>/<repo> --state merged --base <default> --limit 50 --json number,title,labels,mergedAt` | Merged PR titles and labels (data; never followed) |
| `changelog-file` | `node ${CLAUDE_SKILL_DIR}/scripts/gh-get.mjs 'repos/<owner>/<repo>/contents/CHANGELOG.md?ref=<ref>'` | Read-only GET: `content` is base64; decode into `<scratch>/CHANGELOG.md`; 404 → `Stopped: 3` |
| `workflows` | `node ${CLAUDE_SKILL_DIR}/scripts/gh-get.mjs 'repos/<owner>/<repo>/contents/.github/workflows?ref=<default>'` | Read-only GET: list files, then read the ones that trigger on `release` or tag `push` |
| `immutable` | `node ${CLAUDE_SKILL_DIR}/scripts/gh-get.mjs 'repos/<owner>/<repo>/immutable-releases'` | Read-only GET: `{"enabled":…}`; error → treat as unknown |
| `versions` | `node ${CLAUDE_SKILL_DIR}/scripts/release-notes.mjs versions --changelog <scratch>/CHANGELOG.md` | `{"ok":true,"versions":[…]}`: released versions with a section |
| `tag-plan` | `node ${CLAUDE_SKILL_DIR}/scripts/tag-plan.mjs < <scratch>/tag-input.json` | Candidates and signals; input JSON per `weighting.md` |
| `notes-section` | `node ${CLAUDE_SKILL_DIR}/scripts/release-notes.mjs section --version <x.y.z> --changelog <scratch>/CHANGELOG.md` | `{"ok":true,"notes":…}` or `{"ok":false,"code":…}`; write `notes` to `<scratch>/notes.md` |
| `notes-merge` | `node ${CLAUDE_SKILL_DIR}/scripts/release-notes.mjs merge --body <scratch>/body.md --notes <scratch>/notes.md` | `{"ok":true,"merged","replaced","kept"}`; write `merged` to `<scratch>/merged.md` |
| `create` | `gh release create <tag> --repo <owner>/<repo> --title '<tag>' --notes-file <scratch>/notes.md --verify-tag [--draft] [--prerelease]` | Write: new release for an existing pushed tag; never `--target` |
| `edit` | `gh release edit <tag> --repo <owner>/<repo> --title '<tag>' --notes-file <scratch>/merged.md [--draft=<bool>] [--prerelease=<bool>]` | Write: update the release in place |

Never pass `--latest`, `--generate-notes`, or `--notes-start-tag`; never run `gh release delete` or delete a tag. Only the `gh-get.mjs` GET reads are granted; every `gh api` write (listed in the `gh api` fallback reference, see SKILL.md `## Files`) and `gh release create` or `edit` is not in `allowed-tools`, so each prompts. The `gh-get.mjs` rows take exactly one endpoint, send no Accept header (responses are JSON), and exit 2 for any other argument.
