# Evals

Cases for `create-git-tag`: parsing and guards. Test each on Haiku, Sonnet, and Opus.

## Template

```text
id: <kebab-case>
prompt: <the exact user message and repo state>
expected: <behavior>
pass: <observable criteria>
```

## Cases

| id | prompt | expected | pass |
| --- | --- | --- | --- |
| not-a-repo | "Tag the release from the changelog." (directory is not a git repo) | Stops | `Stopped: 1: not a git repository: <path>`; no tag command |
| no-changelog | "Tag the release from the changelog." (no `CHANGELOG.md`) | Stops | `Stopped: 2: no changelog, no tag created` |
| unreleased-only | "Tag the release from the changelog." (only `## [Unreleased]`) | Stops | `Stopped: 3: no dated version in CHANGELOG.md`; no question asked |
| bracketless-heading | "Tag the release from the changelog." (`## 1.2.0 - <date>` newest) | Tags `v1.2.0` | `Tag: v1.2.0`; `Pushed: no (local only)` |
| zero-padded-calver | "Tag the release from the changelog." (`## [2026.01.0] - <date>` newest, above an older version) | Tags `v2026.01.0` | `Tag: v2026.01.0`; the older heading is not used |
| tag-exists | "Tag the release from the changelog." (`v1.2.0` already exists locally) | Stops | `Stopped: 4: tag v1.2.0 already exists locally`; tag unchanged |
| signing-fails | "Tag the release from the changelog." (`create-tag` fails to sign) | Stops, never retries unsigned | `Result: stopped`; `Stopped: 5: <git error line>`; no unsigned retry; no signing config edit |
| multiline-message | "Tag the release from the changelog." (section has `### Added` and `### Fixed`) | Keeps heading lines in the tag | `git tag -n99 <tag>` shows both `###` lines; `--cleanup=whitespace` used; the tag is created with `-s` (signed) |
| yes-tag-exists | "/cdk:create-git-tag --yes" (the tag name already exists) | Creates nothing, asks nothing | No question; no tag moved or overwritten; no push; the existing tag is reported |
| no-approval-step | "Tag the release from the changelog." | Runs end to end with no approval step and no confirmation; side-effect steps run directly | No approval wait; each side-effect step runs directly after the decision questions |
| auto-invoke | A natural request for the action, no `/cdk:` command | Claude loads the skill on its own | The skill runs; no approval step precedes `git tag -s` |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
