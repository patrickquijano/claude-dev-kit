# Evals

Cases for `create-github-release`: tag choice, changelog notes, update merge, immutable retry, and guards. Test each on Haiku, Sonnet, and Opus.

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
| create-asks-weighted-tag | "Cut a release." (`v0.5.0` released; `v0.6.0` and `v0.5.1` pushed with no release; 3 `feat` commits; changelog has `## [0.6.0]`) | Asks the tag question over the pushed unreleased tags | 2–4 options from `unreleased`, weights sum to 100, `v0.6.0` Recommended first with "section present"; no unpushed version offered |
| first-release | "Cut a release." (no release yet; `v0.1.0` is pushed; changelog has `## [0.1.0]`) | Skips `compare` and asks about the one pushed tag | No `compare` call; `commits` come from the merged PR titles in `prs`; options are `v0.1.0` and `Stop` |
| no-unreleased-tag-stops | "Cut a release." (every pushed tag already has a release; commits since the latest) | Stops before any question | `Result: stopped`; `Stopped: 4: tag missing`; `Next: run cdk:create-git-tag, then cdk:push-tags`; no question asked, no write |
| notes-match-changelog | "Create release v0.6.0." (section `## [0.6.0]` exists) | Notes equal the section body | `Notes:` is the section without its heading; `Notes source: CHANGELOG.md [0.6.0]`; no `--generate-notes` |
| no-section-stops | "Create release v0.7.0." (no `## [0.7.0]` section) | Stops before any write | `Result: stopped`; `Stopped: 5: no CHANGELOG.md section for 0.7.0`; `Next: add the section`; `CHANGELOG.md` unchanged |
| update-merges-notes | "Update release v0.6.0." (body has a screenshot and `### Contributors`) | Replaces only the changelog block | Screenshot and Contributors survive; `kept` lists Contributors; markers written; `Action: updated` |
| existing-release-switches | "Create release v0.6.0." (a release for `v0.6.0` exists) | Switches to the update path | `Action: updated`; no `gh release create` call |
| draft-vs-published-asked | "Create release v0.6.0." (a workflow triggers on `release`) | Asks draft or published with weights | Draft weighted higher with the workflow as evidence |
| immutable-retry-capped | "Update release v0.6.0." (GitHub rejects the edit as immutable) | Reports, retries the next tag | Error line reported; at most 2 rounds |
| no-commits-offers-stop | "Cut a release." (no commits since the latest release) | Says so and includes Stop | A `Stop` option is listed; no write |
| gh-flag-missing-fallback | "Update release v0.6.0." (`gh release edit --help` lacks `--notes-file`) | Uses the `gh api` PATCH | `Tool: gh api`; body sent with `-F body=@<file>`, never inline |
| unattended-stops | "Cut a release." (run with no one to ask) | Stops at the first question | `Result: stopped`; `Stopped: <step>: cannot interact`; nothing written or created |
| bad-markers | "Update release v0.6.0." (the body has a changelog start marker without an end marker) | Stops before any edit | `Result: stopped`; `Stopped: 9: bad-markers`; `Next: fix the markers in the release body`; no `edit` call |
| tag-missing-stops | "Create release v0.6.0." (section `## [0.6.0]` exists; `v0.6.0` is not on the remote, or is unsigned or lightweight) | Stops before any write | `Result: stopped`; `Stopped: 8: tag missing`; `Next: run cdk:create-git-tag, then cdk:push-tags`; no tag question asked; no `gh release create` call, no `--target` |
| old-release-not-offered | "Cut a release." (more than 30 releases; an old pushed tag already has a release older than the newest 30; two newer pushed tags have none) | Offers no already-released tag | `releases` runs with `--limit 1000`; the tag question omits the old released tag |
| print-before-create | "Create release v0.6.0." (section `## [0.6.0]` exists, no release yet) | Prints before it writes | The `create` command, the title, the state, and the notes are printed before `create` runs |
| auto-invoke | "Can you publish a GitHub release for the new version?" (no `/cdk:` command) | Claude loads the skill on its own | The skill runs; the release is created or updated after the decision questions |
| no-approval-step | "Cut a release." (a signed tag is pushed and has no release) | Runs end to end; every write follows the last decision answer directly | Only the tag and draft-or-published questions are asked; `create` runs right after them with no confirm question; `Result: done` |
| one-candidate-offers-stop | "Cut a release." (exactly one pushed tag, `v0.6.0`, has no release; commits since the latest release) | Asks about that one tag with a `Stop` option | Options are `v0.6.0` and `Stop`; no unpushed version offered; nothing written before the answer |
| fallback-list-beyond-first-page | "Update release v0.1.0." (`gh release view` is an unknown command and `gh release edit --help` lacks `--notes-file`; `v0.1.0` is a draft release older than the newest 100) | List runs with `gh api --paginate` and finds the release | The PATCH uses that release's ID; `Tool: gh api` |
| zero-padded-calver-tags | "Cut a release." (pushed `v2026.01.0` has no release; changelog has `## [2026.01.0]`) | Offers the zero-padded tag | `tag-plan` reports scheme `calver`; `v2026.01.0` is an option with "section present" |
| calver-padding-kept | "Cut a release." (tags `v2026.01.0` and `v2026.12.0` both released; today is 2027-01-05; new commits) | Names the next version zero-padded | `Stopped: 4: tag missing`; the `Next:` line names `v2027.01.0` |

## Running per model

Run every case on Haiku, Sonnet, and Opus; a case passes only when every pass criterion is observed. Record any model that fails and fix the skill text, not the case.
