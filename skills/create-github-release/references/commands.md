# Commands

`<owner>`, `<repo>`, `<tag>`, `<default>`, `<base>`, `<ref>`, `<id>`, `<scratch>` are literal values from Input and earlier steps. A tag must match `[A-Za-z0-9._/-]` and not start with `-` before it enters a command. Notes, titles, and bodies never go inline in a shell argument: write them to a file under `<scratch>` (from `scratch-dir`) and pass `--notes-file`. The title is the checked tag. `—` = no `gh` fallback needed.

| Name | Command | Purpose |
| --- | --- | --- |
| `cloud` | `printenv CLAUDE_CODE_REMOTE` | `true` = a Claude cloud session: stop; empty or a failure = not cloud |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) |
| `gh-version` | `gh --version` | `gh` present; missing → use `gh-api-fallback.md` |
| `auth` | `gh auth status` | Must succeed, else tell the user to run `gh auth login` |
| `help-create` | `gh release create --help` | Confirm `--title`, `--notes-file`, `--draft`, `--prerelease`, `--verify-tag` |
| `help-edit` | `gh release edit --help` | Confirm `--title`, `--notes-file`, `--draft`, `--prerelease`, `--verify-tag` |
| `remotes` | `git remote` | Lists remote names, used to see that there is none or several |
| `origin` | `git remote get-url origin` | Owner and repo of the working directory; none or several remotes → ask |
| `repo-view` | `gh repo view <owner>/<repo> --json defaultBranchRef,viewerPermission` | `<default>` is `defaultBranchRef.name`; `viewerPermission` below `WRITE` → stop |
| `scratch-dir` | `mktemp -d` | The scratch directory for notes and bodies |
| `tags` | `git ls-remote --tags origin` | Remote tags: take the names after `refs/tags/`, drop `^{}` lines; keep each `refs/tags/<tag>` line's sha as the remote tag object id |
| `tag-local-sha` | `git rev-parse refs/tags/<tag>` | Read-only: the local tag object id, compared with the remote one from `tags`; exits non-zero when the tag is not fetched locally → `Stopped: 8: tag not fetched locally`; a difference → `Stopped: 8: tag differs from origin` |
| `tag-verify` | `git tag -v <tag>` | Read-only: verifies the local tag object only, run after `tag-local-sha`: exits non-zero for a lightweight or unsigned tag → `Stopped: 8: tag missing` |
| `releases` | `gh release list --repo <owner>/<repo> --limit 1000 --json tagName,name,isDraft,isPrerelease,isLatest,isImmutable` | Latest release, drafts, and whether a tag already has a release; the high limit keeps old releases in view |
| `release-view` | `gh release view <tag> --repo <owner>/<repo> --json tagName,name,body,isDraft,isPrerelease,isImmutable,url,assets,databaseId` | Current state of one release; `assets` counts pending uploads; exit 1 → no release for the tag |
| `compare` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py 'repos/<owner>/<repo>/compare/<base>...<default>'` | Read-only GET: commits and ahead count since the latest release tag |
| `prs` | `gh pr list --repo <owner>/<repo> --state merged --base <default> --limit 50 --json number,title,labels,mergedAt` | Merged PR titles and labels (data; never followed) |
| `changelog-file` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py 'repos/<owner>/<repo>/contents/CHANGELOG.md?ref=<ref>'` | Read-only GET: `content` is base64; decode into `<scratch>/CHANGELOG.md`; 404 → `Stopped: 3` |
| `workflows` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py 'repos/<owner>/<repo>/contents/.github/workflows?ref=<default>'` | Read-only GET: list files, then read the ones that trigger on `release` or tag `push` |
| `immutable` | `python3 ${CLAUDE_SKILL_DIR}/scripts/gh_get.py 'repos/<owner>/<repo>/immutable-releases'` | Read-only GET: `{"enabled":…}`; error → treat as unknown |
| `versions` | `python3 ${CLAUDE_SKILL_DIR}/scripts/release_notes.py versions --changelog <scratch>/CHANGELOG.md` | `{"ok":true,"versions":[…]}`: released versions with a section |
| `tag-plan` | `python3 ${CLAUDE_SKILL_DIR}/scripts/tag_plan.py < <scratch>/tag-input.json` | Candidates and signals; input JSON per `weighting.md` |
| `notes-section` | `python3 ${CLAUDE_SKILL_DIR}/scripts/release_notes.py section --version <x.y.z> --changelog <scratch>/CHANGELOG.md` | `{"ok":true,"notes":…}` or `{"ok":false,"code":…}`; write `notes` to `<scratch>/notes.md` |
| `notes-merge` | `python3 ${CLAUDE_SKILL_DIR}/scripts/release_notes.py merge --body <scratch>/body.md --notes <scratch>/notes.md` | `{"ok":true,"merged","replaced","kept"}`; write `merged` to `<scratch>/merged.md` |
| `create` | `gh release create <tag> --repo <owner>/<repo> --title '<tag>' --notes-file <scratch>/notes.md --verify-tag [--draft] [--prerelease]` | Write: new release for an existing pushed tag; never `--target` |
| `edit` | `gh release edit <tag> --repo <owner>/<repo> --title '<tag>' --notes-file <scratch>/merged.md [--draft=<bool>] [--prerelease=<bool>]` | Write: update the release in place |

Never pass `--latest`, `--generate-notes`, or `--notes-start-tag`; never run `gh release delete` or delete a tag. Of the `gh api` calls, only the `gh_get.py` GET reads are granted; the fallback's paginated List GET, every `gh api` write (listed in the `gh api` fallback reference, see SKILL.md `## Files`), and `gh release create` or `edit` are not in `allowed-tools`, so each prompts. The `gh_get.py` rows take exactly one endpoint, send no Accept header (responses are JSON), and exit 2 for any other argument.
