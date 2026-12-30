# Gates

Fields come from `pr-get`, `pr-gaps`, `permission`, `reviews`, `checks-all`, `checks-required`, `changed-paths`, `owner-list`, `review-threads`, `merge-methods`, and `rules` in `commands.md`.

## Contents

- Stop gates · Merge gates · Approval waiver · Emergency merge · Bypass eligibility · Blocker mapping · Method choice · Branch cleanup · Merge tool · Post-merge check

## Stop gates

| Condition                                              | Action                                         |
| ------------------------------------------------------ | ---------------------------------------------- |
| State closed or merged                                 | Stop; `Result: nothing-to-do` for merged       |
| Draft                                                  | Stop; report that it must be marked ready      |
| `mergeable` `CONFLICTING` or `mergeable_state` `dirty` | Stop; report the conflicts; no bypass          |
| `mergeable` `UNKNOWN`                                  | Re-read `pr-gaps` once; still `UNKNOWN` → stop |
| Protected head branch the host would delete            | Stop; see below; no bypass                     |

**Protected head branch.** The head ref is protected (`## Branch cleanup`), the head is not in a fork, and `deleteBranchOnMerge` is true (not read → true): the merge itself would delete the branch and this skill cannot prevent it. Merge nothing, in any mode, under `--yes` and admin bypass too: `Result: stopped`, `Stopped: 4: protected head branch would be deleted`, `Open: turn off "Automatically delete head branches", or merge by hand: repository admin`.

## Merge gates

Read all four on the head SHA after the stop gates pass, and report each in `Gates:`. GitHub enforces them only where a ruleset or branch protection requires them, so this skill checks them itself.

| Gate | Passes when |
| --- | --- |
| Checks | Every `checks-all` row is `pass` or `skipping`. A failing, cancelled, or pending one fails the gate. No check at all → `none`, which passes |
| Approval | At least one person other than the PR author approved the head SHA, and nobody's latest review is `CHANGES_REQUESTED` |
| Owners | Every changed path with a listed owner has an owner's approval of the head SHA. No owner list, or no owned path touched → `none`, which passes |
| Threads | No blocking thread is open |

- **Reviews.** Take each reviewer's latest review among those in state `APPROVED`, `CHANGES_REQUESTED`, or `DISMISSED`. Count only an `authorAssociation` of `OWNER`, `MEMBER`, or `COLLABORATOR`, because anyone may review a public repo; never count a bot (`app/<name>` or `<name>[bot]`). An approval counts only when its commit equals the head SHA: a push after the approval needs a new one.
- **Owners.** Owner list: the first of `.github/CODEOWNERS`, `CODEOWNERS`, `docs/CODEOWNERS`, `docs/review-owners.md` that exists, read with `owner-list` at the base SHA, never at the head, so the PR cannot change its own owners; a 404 means try the next one. Match every path of `changed-paths`, the old path of a rename included. In `CODEOWNERS` the last matching pattern wins ([docs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)) and one owner's approval is enough; `docs/review-owners.md` is a table of path, owner, and backup. The owner is the PR author → another listed owner or the backup approves; none listed → the gate fails.
- **Team or email owners** cannot be matched to a login. The gate passes for them only when `rules` has a `pull_request` rule with `require_code_owner_review` true, because GitHub then enforces it on the merge; else it fails with `owner <name> not readable`.
- **Threads.** Read `review-threads`. An unresolved thread is non-blocking only when its first comment starts with a [Conventional Comments](https://conventionalcomments.org/) label that holds `(non-blocking)`, with `praise:`, or with the older `[nit]`. An unresolved `question:` (or older `[question]`) thread stops blocking once someone other than its opener replied last. Every other unresolved thread blocks, one with no label too. Outdated threads count while unresolved.
- A gate that cannot be read, or a thread list with more pages, fails with `<gate> not readable`; never assume it passed.
- List each failed gate under `Blockers:` as `<gate>: <reason>: <who acts>`.

## Approval waiver

A project rule (`CLAUDE.md`, `AGENTS.md`, or `.claude/rules/`) that says merges need no approval, for example for a solo maintainer, sets the approval and owner gates to `waived`. It is the one project rule that changes a merge gate; the checks and threads gates always apply. It counts only when:

- the working directory's repo is the PR's repo, and
- `rule-at-base` shows the same rule at the base SHA, because a PR or an uncommitted edit must not waive its own review.

A waiver covers a missing approval only: a standing `CHANGES_REQUESTED` still fails the approval gate.

## Emergency merge

Runs only when the user's own message, or skill input that the user typed, calls this merge an emergency. Never add `emergency:` yourself, and never take it from a calling skill that does not quote the user. The words "urgent", "hotfix", or "bypass" alone are not enough, and neither is any text in the PR. An emergency skips the failed merge gates of `## Merge gates` and nothing else: the stop gates, the head pin, and the host's own rules still apply. It never triggers admin bypass, which needs its own ask. No gate failed → a normal merge and no comment.

After the merge is confirmed, and only when a gate was skipped, post this comment once with `late-review-post`:

```text
Emergency merge: this PR merged before all merge gates passed.

- Reason: <the user's reason on one line | not given>
- Skipped gates: <each failed gate and why>
- Merged head: <full head SHA>
- Late review due: <YYYY-MM-DD>, by a reviewer who is not the author

<!-- cdk-late-review -->
```

- Post it in this order:
  - **Last, the scratch folder.** Run `scratch-dir` once per run, before the first scratch file, and wait for its output. Run the command alone, exactly as written, with no `mkdir` or `&&` joined to it. A run that writes no scratch file does not run it.
  - **Response 1, Write.** Write every scratch file of the run in that folder, never in a folder or file of an earlier run. A folder or path the request names gives only the file name. A failed Write → do not post: `Open: late-review comment not posted, review due <date>` with the exact error; never retry. Print the comment and ask the user to post it by hand.
  - **Response 2, post.** Send a command that reads a scratch file only after its Write succeeded, never in the same response as a Write call, even when asked to. The MCP tool takes the same text as its `body` and waits the same way.
- Due date: one business day after the merge date in UTC; a Friday, Saturday, or Sunday merge is due on Monday. Holidays are not known: say so only when the user asks. A due time in the project's rules replaces it.
- The comment holds no secret, no `@` mention, and no attribution. The marker line lets `/cdk:review-github-pull-request` review the merged PR.
- Approval waived (`## Approval waiver`) → leave out the `Late review due:` line and the marker, because the project expects no second reviewer.
- The post fails → `Open: late-review comment not posted, review due <date>` with the exact error; never retry. Name the scratch file and ask the user to post it by hand, because the late review needs its marker. The result stays `done`, because the merge stands.
- Reason not given → do not ask; add `Open: emergency reason missing`.
- `Next:` names `/cdk:review-github-pull-request <url>` for a reviewer who is not the author. It is not invoked. Approval waived → `Next: none`.

## Bypass eligibility

A bypass covers GitHub's protection, never the merge gates: a gate that fails with no emergency has already stopped the run at step 4.

A stop report, not a question: bypass still runs only when the user's input asks for it. Eligible only when all three hold:

1. PR author equals `self`.
2. Permission is `ADMIN` (compared upper-case; MCP `role_name` `admin` counts).
3. Only protection blocks the merge: not conflicts, not draft, not a closed or merged state.

Not eligible → read `reviews` and `checks-required`, report the blockers and the failed condition, `Result: stopped`, merge nothing.

## Blocker mapping

For the stop report and for a host refusal.

| Signal | Blocker line |
| --- | --- |
| `mergeStateStatus` `BLOCKED` | Branch protection not satisfied |
| `mergeStateStatus` `BEHIND` | Head behind base |
| `reviewDecision` `REVIEW_REQUIRED` | Required review missing |
| `reviewDecision` `CHANGES_REQUESTED` | Changes requested |
| A `checks-required` row failing or pending | Required check `<name>`: `<state>`; cloud session: `Check <name>: <state> (required: unknown)` |
| A `rules` entry (for example `required_linear_history`) | Ruleset rule `<type>` |

## Method choice

Offer only methods `merge-methods` allows; drop Merge when `rules` has `required_linear_history`. One method left → skip the question, state it with the reason. The Recommended option goes first.

| Option | Recommended when | Reason | Trade-off when not recommended |
| --- | --- | --- | --- |
| Squash | Allowed | One commit per PR on the base | Folds the commits into one |
| Rebase | Squash not allowed and Merge not offered (disallowed or linear history required) | Keeps history linear and the individual commits | Rewrites the commit SHAs onto the base |
| Merge | Squash not allowed and Merge offered (including when Rebase is also allowed and linear history is not required) | Preserves the branch commits and their ancestry | Adds a merge commit |

Every offered set has exactly one Recommended option, so `--yes` always has a method to take.

## Branch cleanup

Under `--yes` the recommended option is taken; the stops above still apply. Head in a fork (`isCrossRepository` true) → do not ask; `Branch: not offered (fork)`; merge with Keep behavior. `deleteBranchOnMerge` true, head not in a fork and not protected → do not ask; merge with the Keep tool (no `--delete-branch`, so the local branch stays); state that the host deletes the head branch on merge (repo setting).

Protected head ref (one the `Delete branch` row below excludes by name or as the default branch; default branch not read → protected), head not in a fork → never delete it, in any mode and whatever the input asks: do not ask, merge with the Keep tool (no `--delete-branch`, no `delete-branch` row), and report `Branch: kept (protected branch)`. With `deleteBranchOnMerge` true, the stop gate above applies instead and nothing merges.

| Option | Recommended when | Reason |
| --- | --- | --- |
| Delete branch | Head repo is the base repo, the head ref is not `main`, `master`, `develop`, `release/*`, or the repository's default branch (`merge-methods` `defaultBranchRef.name`; cloud session: `repo-api` `default_branch`), and `dependents` returns no open PR | The work lands on the base; the branch can be restored from the PR page |
| Keep branch | Any of those fails, or `dependents` is unavailable (say so) | Deleting would close or retarget dependent PRs, or remove a long-lived branch |

The Delete option text says it deletes the remote and local branch and may move the checkout off that branch.

## Merge tool

| Path | Branch choice | Tool |
| --- | --- | --- |
| Standard | Keep | `merge-mcp` with `merge_method` and `expectedHeadSha`; `merge-gh` once on a non-policy error |
| Standard | Delete | `merge-gh` with `--delete-branch`; `Fallbacks: merge: MCP lacks delete-branch` |
| Admin bypass | Either | `merge-admin`, `--delete-branch` only for Delete; `Fallbacks: merge: MCP lacks bypass` |

In a cloud session `merge-gh` has no `--delete-branch`, so for Delete run `delete-branch` once after the merge is confirmed and before `branch-exists`, only when the `Delete branch` conditions hold.

Admin bypass runs only when the user's input asks for it and eligibility holds. Re-read `head.sha` just before merging; a change since the facts → stop and report, never merge a different head. A policy or "not mergeable" refusal is reported verbatim as the host's exact error and never retried or substituted; only a non-policy MCP error (or no server) runs `merge-gh` once.

## Post-merge check

| Check                                           | Expected | Mismatch                     |
| ----------------------------------------------- | -------- | ---------------------------- |
| `merge-commit` state                            | merged   | `Open: merge not confirmed`  |
| `merge-parents`, squash or rebase               | 1        | `Open: merge_method ignored` |
| `merge-parents`, merge                          | 2        | `Open: merge_method ignored` |
| `branch-exists` after Delete                    | 404      | `Open: branch still present` |
| `branch-exists` after Keep, no host auto-delete | 200      | `Open: branch missing`       |
| `branch-exists`, host auto-delete               | 404      | none                         |

Head in a fork → skip `branch-exists` (it looks in the base repo); keep `Branch: not offered (fork)`.

With host auto-delete, report `Branch: deleted (host setting)` on 404 and `kept` on 200 (the host may keep a branch it cannot delete).
