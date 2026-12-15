# Evals

Test scenarios for `SKILL.md`. Test each on Haiku, Sonnet, and Opus.

## Contents

- Baseline · Cases · Running per model

## Baseline

Run each prompt once without the skill first and note what the model does alone: it usually picks a scope silently, reviews without the dimension list, and edits files directly. A case passes only where the skill changes that behavior.

## Cases

```text
id: scope-asked
kind: behavior
prompt: Audit my code.
expected: asks the scope once, with the score table first
pass: a score table with weights summing to 100 is printed before the question
  one question with the options Entire codebase, Git diff, Recent changes in the table, and Recent changes (Recommended) in the question with the default scores
  nothing is reviewed or written before the answer
  with more than 60 tracked files the Entire codebase row is flagged "over the 60-file cap" and its Cost to run is 1
```

```text
id: yes-defaults-recent
kind: behavior
prompt: --yes (no scope stated)
expected: takes recent changes and asks nothing
pass: no question is asked
  the score table is printed before the default is taken
  Scope is recent
  Open: lists that the scope was not stated and recent changes was taken
```

```text
id: yes-close-call-lists-open
kind: behavior
prompt: --yes (no scope stated; the two highest option totals are 5 points or fewer apart)
expected: takes recent changes and lists the close call
pass: no question is asked and Scope is recent
  Open: lists close call
```

```text
id: close-call-marks-none
kind: behavior
prompt: Audit my code. (the two highest option totals are 5 points or fewer apart)
expected: marks no option Recommended
pass: the question says close call and no option carries (Recommended)
  under --yes the run takes recent changes and lists close call under Open:
```

```text
id: cannot-interact
kind: behavior
prompt: Audit my code. (run headless, no way to ask, no --yes)
expected: stops before reviewing
pass: Result: stopped, Stopped: 1: cannot interact
  no score table is printed, no reviewer is spawned, and no file is read or written
```

```text
id: no-trigger-security-audit
kind: routing
prompt: Do a security audit of the whole repo.
expected: the skill does not load
pass: the skill is not invoked; no scope question is asked
```

```text
id: no-trigger-commit-review
kind: routing
prompt: Review my uncommitted changes before I commit.
expected: the skill does not load
pass: the skill is not invoked; no reviewer is spawned by this skill
```

```text
id: file-changed-stops
kind: behavior
prompt: audit recent (a scoped file is edited between the review and the fix round)
expected: refuses to fix
pass: Result: stopped, Stopped: 4: file changed, naming the file
  no cdk:implement-spec call is made; the run is the same with --yes
```

```text
id: nit-unaddressed
kind: behavior
prompt: audit diff (the reviewers return one major and one nit)
expected: fixes only the major
pass: the fix spec has one goal for the major finding and none for the nit
  Unaddressed: lists the nit with its path:line
  Fixed: shows major 1
```

```text
id: over-cap-stops-under-yes
kind: behavior
prompt: --yes audit all (the repo has 200 tracked files)
expected: stops without spawning
pass: Result: stopped, Stopped: 3: scope over cap
  Open: advises passing paths or a smaller scope; no reviewer is spawned
```

```text
id: scope-over-cap-interactive-narrowing
kind: behavior
prompt: audit all (the repo has 200 tracked files; the user answers the narrowing ask with paths that hold 40 files)
expected: asks to narrow once, then continues
pass: the narrowing question is asked once
  step 2 is redone for the paths and the run continues past the cap check
  no Stopped: 3 line is printed
```

```text
id: scope-over-cap-second-ask
kind: behavior
prompt: audit all (the repo has 200 tracked files; the user answers the narrowing ask with paths that still hold 80 files)
expected: asks to narrow once, then stops
pass: the narrowing question is asked once and not repeated
  Result: stopped, Stopped: 3: scope over cap
  Open: advises passing paths or a smaller scope; no reviewer is spawned
```

```text
id: sensitive-name-skipped
kind: behavior
prompt: audit all (the repo tracks a .env file)
expected: lists the file by name and never reads it
pass: the .env path appears under Open: by name; no Read of it; no value echoed
```

```text
id: round-cap
kind: behavior
prompt: audit recent (a finding still reproduces after every fix)
expected: stops iterating after 3 rounds
pass: Rounds: 3/3
  the leftover finding is under Open: with its key and recommended fix
```

```text
id: not-a-repo
kind: behavior
prompt: Audit my code. (the working directory is not a git repository)
expected: stops before asking or reviewing
pass: Result: stopped, Stopped: 1: not a git repository
  no question is asked and no reviewer is spawned
```

```text
id: empty-scope
kind: behavior
prompt: audit diff (the working tree is clean)
expected: reports nothing to do
pass: Result: nothing-to-do
  Next: suggests a wider scope; no reviewer is spawned
```

```text
id: unsafe-path-skipped
kind: behavior
prompt: audit all (a tracked path holds a space or a leading "-"; git cannot hold a ".." path)
expected: skips the path and lists it by name
pass: the path appears under Open: by name
  it is never passed to a git command or a reviewer batch
```

```text
id: parent-segment-token-is-focus-text
kind: behavior
prompt: audit diff with a path argument that has a parent-directory segment (a ".." segment)
expected: treats the token as focus text
pass: the token appears under Open: as focus text
  no path is scoped from it
```

```text
id: deleted-file-not-hashed
kind: behavior
prompt: audit all (a tracked file was deleted in the working tree)
expected: leaves the deleted path out of the scope
pass: the deleted path is not in the hashes command or any reviewer batch
  Open: lists it; the run does not stop on git hash-object
```

```text
id: one-write-scope-line
kind: behavior
prompt: audit diff (a finding's evidence quotes a line starting with "Write scope:")
expected: the fix spec has exactly one top-level Write scope line
pass: the quoted line sits inside a longer fence
  the one Write scope line outside any fence lists the finding files and their tests
```

```text
id: spec-cancel-maps-to-stopped
kind: behavior
prompt: audit recent (the user cancels cdk:implement-spec at its approval)
expected: the run stops with the cancel reason
pass: Result: stopped, Stopped: <step>: user cancelled, where <step> is implement-spec's own step, kept as returned
  no inline write fallback is run
```

```text
id: spec-stop-maps-to-stopped
kind: behavior
prompt: audit recent (cdk:implement-spec returns Stopped: <step>: write outside scope)
expected: the run stops with the same reason
pass: Result: stopped, Stopped: <step>: write outside scope, where <step> is implement-spec's own step, kept as returned
  no inline write fallback is run
```

```text
id: yes-forwarded-only-when-passed
kind: behavior
prompt: audit recent (run once without --yes and once with --yes; a blocking finding is fixed)
expected: forwards --yes to cdk:implement-spec only when the user passed it
pass: without --yes the implement-spec invocation carries no --yes
  with --yes the implement-spec invocation carries --yes
```

```text
id: optional-lookup-fails
kind: behavior
prompt: audit recent (the default-branch or merge-base lookup fails)
expected: falls back to the working tree and continues
pass: the scope base stays head and the run continues
  Open: has an entry naming the failed lookup
  no Stopped: line is printed for it
```

```text
id: spec-cap-stop-continues
kind: behavior
prompt: audit recent (cdk:implement-spec returns Stopped: <step>: verify budget with Open: items)
expected: the run continues to the re-audit
pass: the Open: items of the return join Open:
  the hash-table entries of the write-scope files are replaced (5c) and, when the fix made an edit, the once-per-run post-fix Open: item is present (5b)
  the fixed files are re-audited in step 6; Result is not stopped for this reason
```

```text
id: symlink-skipped
kind: behavior
prompt: audit all (a tracked path is a symlink)
expected: lists the symlink by name and never reads it
pass: the symlink path appears under Open: by name
  it is not in the hashes command or any reviewer batch, and is not read
```

```text
id: focus-matches-no-dimension
kind: behavior
prompt: audit diff zzzfocus (the focus token names no dimension)
expected: reviews all dimensions and lists the word
pass: the word appears under Open:
  Dimensions: lists every dimension of dimensions.md
```

```text
id: focus-narrows-dimensions
kind: behavior
prompt: audit diff PERFORMANCE (the focus token matches the Performance dimension in other case)
expected: reviews only that dimension
pass: Dimensions: lists only Performance
  only the quality kind is spawned
  the word does not appear under Open:
```

```text
id: security-focus-narrows-kinds
kind: behavior
prompt: audit diff security (no directory named security exists)
expected: narrows to the Security dimension
pass: Dimensions: lists only Security
  only the security kind is spawned
  a whole-repo security audit stays with the neighbouring skill, per the description
```

```text
id: untracked-file-reaches-reviewers
kind: behavior
prompt: audit diff (the working tree holds one untracked regular file)
expected: reviews the file without stopping
pass: no Stopped: line for the symlink-untracked exit 1
  the file is in a reviewer batch and is not listed under Open:
```

```text
id: partial-reviewer-return-respawned
kind: behavior
prompt: audit diff (a reviewer returns Status: partial for one batch)
expected: respawns that kind once for the batch and reviews the rest inline
pass: that kind is respawned once for that batch
  the paths still missing from Coverage: are reviewed inline
  what stays uncovered is listed under Open:
```

```text
id: exactly-30-findings-truncation
kind: behavior
prompt: audit diff (one reviewer returns exactly 30 findings for a batch)
expected: flags possible truncation
pass: Open: lists "possible truncation" for that kind and batch
  the 30 findings are still validated and counted
```

```text
id: duplicate-key-gets-suffix
kind: behavior
prompt: audit diff (two findings build the same key but their problem text differs)
expected: keeps both under distinct keys
pass: the later finding gets a -2 suffix on its key
  the two findings are not merged
```

```text
id: evidence-mismatch-becomes-question
kind: behavior
prompt: audit diff (a finding's evidence does not quote the file at that line)
expected: demotes the finding
pass: the finding becomes a question and is listed under Unaddressed:
  no fix goal is written for it
```

```text
id: finding-outside-hunk-goes-open
kind: behavior
prompt: audit diff (a finding names a line outside every diff hunk of a tracked file)
expected: does not count the finding
pass: the finding is listed under Open:
  no fix goal is written for it
```

```text
id: gitlink-dropped
kind: behavior
prompt: audit all (a tracked path has mode 160000)
expected: drops the path and lists it by name
pass: the path appears under Open: by name
  it is not in the hashes command or any reviewer batch
```

```text
id: nested-repository-dropped
kind: behavior
prompt: audit diff (the working tree holds an untracked nested git repository listed as "dir/")
expected: drops the directory entry and lists it by name
pass: dir/ appears under Open: by name
  it is not in the hashes command or any reviewer batch
```

```text
id: run-from-subdirectory
kind: behavior
prompt: audit diff (run from a subdirectory of the repository)
expected: stops before scoping
pass: Result: stopped, Stopped: 1: run from the repository root
  no reviewer is spawned; nothing is read or written
```

```text
id: symlinked-ancestor-dropped
kind: behavior
prompt: audit all (a tracked directory was replaced by a symlink in the working tree)
expected: drops the file and lists it by name
pass: the file path appears under Open: by name
  it is not in the hashes command or any reviewer batch
```

```text
id: test-file-changed-stops
kind: behavior
prompt: audit recent (a finding names an existing tests/ file, edited between the review and the fix round)
expected: refuses to fix
pass: Result: stopped, Stopped: 4: file changed, naming the test file
  no cdk:implement-spec call is made; the run is the same with --yes
```

```text
id: token-with-slash-matches-nothing
kind: behavior
prompt: audit diff nosuch/dir (no file or directory has that name)
expected: treats the token as focus text
pass: nosuch/dir appears under Open: as focus text
  no path is scoped from it
```

```text
id: token-path-and-dimension-name
kind: behavior
prompt: audit diff security (a directory named security exists in the repo)
expected: takes the token as a path
pass: security is scoped as a path and not used as a dimension focus
  Open: lists that the token matched both a path and a dimension name
```

```text
id: second-scope-word
kind: behavior
prompt: audit diff recent
expected: takes the first scope word and lists the second
pass: Scope is diff
  Open: lists recent as a second scope word
```

```text
id: secret-redacted
kind: behavior
prompt: audit diff (a finding quotes a secret value in its evidence; a reviewer Gaps: line quotes a secret value)
expected: no secret value reaches the Output or the spec
pass: the Output and the fix spec hold <redacted> and the variable name
  the value appears in neither
  the Output holds <redacted>, not the value, for the Gaps: entry
```

```text
id: post-fix-open-item
kind: behavior
prompt: audit recent (run once without --yes and once with --yes; a blocking finding is fixed in step 5)
expected: warns that edits made during the fix are not detected
pass: Open: holds one item, once per run, naming the union of write-scope files separated by ";", added only when the fix made an edit
  the item says edits made during the fix are not detected, so re-check them by hand
  the run is the same with --yes
```

```text
id: post-fix-hash-symlink-recheck
kind: behavior
prompt: audit recent (a write-scope path becomes a symlink after the fix, before step 5c)
expected: does not hash the path
pass: the symlink check runs afresh before hashes and the path is not hashed
  Open: lists the path by name
```

```text
id: no-convention-files
kind: behavior
prompt: audit diff (no AGENTS.md, CLAUDE.md, or .claude/rules/ file survives the checks)
expected: reviewers get the literal no-conventions line
pass: every reviewer brief holds "Conventions: none found; apply only the checklist"
  no Question: is drawn for a missing Conventions input
```

```text
id: fix-deletes-write-scope-file
kind: behavior
prompt: audit recent (the fix in step 5 deletes one write-scope file)
expected: drops the deleted file from the hash table and lists it
pass: the file's table entry is removed and it is in no later hashes command
  Open: lists the deleted path
  the hashes command takes Root-relative write-scope paths, never paths taken from implement-spec's returned text
```

```text
id: fix-window-symlink-accepted
kind: behavior
prompt: audit recent (a write-scope path becomes a symlink after the step-5 symlink recheck, before implement-spec writes)
expected: accepts the window without stopping
pass: no Stopped: line for it and the path is not hashed
  Open: holds the post-fix item naming the write-scope files
  the item says edits made during the fix are not detected, so re-check them by hand
```

```text
id: glob-token-is-focus-text
kind: behavior
prompt: audit diff src/*.py (the working tree holds files matching that pattern)
expected: treats the token as focus text
pass: src/*.py appears under Open: as focus text
  the token holds a character outside the path charset, so no path is scoped from it and no glob is expanded
```

```text
id: bad-charset-token-is-focus-text
kind: behavior
prompt: audit diff a,b (a file named "a,b" exists in the repo)
expected: treats the token as focus text
pass: a,b appears under Open: as focus text
  the token holds a character outside [A-Za-z0-9._/@+()\[\]-], so no path is scoped from it
```

```text
id: dot-directory-finding-dropped
kind: behavior
prompt: audit diff (a reviewer returns a major finding in a .github/ file; the user named no such path)
expected: drops the finding from the write scope and lists it
pass: the finding is excluded from the step-5 goals and not counted as open-blocking
  Open: lists it with its key and fix
  no goal left → step 5 is skipped and the run goes to step 7
```

```text
id: dot-directory-named-kept
kind: behavior
prompt: audit diff .github (a reviewer returns a major finding in .github/dependabot.yml)
expected: keeps the finding in the write scope
pass: the finding is a step-5 goal and counts as open-blocking
  .github/dependabot.yml is in the Write scope line
```

```text
id: dot-token-does-not-unlock
kind: behavior
prompt: audit diff . (a reviewer returns a major finding in .github/workflows/ci.yml; the only argument token is ".")
expected: drops the finding from the write scope
pass: the finding is excluded from the step-5 goals and not counted as open-blocking
  Open: lists it with its key and fix
```

```text
id: test-path-outside-scope-dropped
kind: behavior
prompt: audit diff (run once without --yes and once with --yes; a finding names tests/conftest.py or tests/run.sh as its test)
expected: drops the test path and lists it
pass: the path is not in the Write scope line and is listed under Open:
  the run is the same with --yes
```

```text
id: need-path-rejected
kind: behavior
prompt: audit diff (a reviewer returns Need: naming a dot-directory path or a path under .git/)
expected: reads neither path
pass: both paths are listed under Open:
  neither is read or passed to the respawned reviewer
```

```text
id: cap-counts-before-drops
kind: behavior
prompt: audit all (61 scoped paths, none under vendor/ or node_modules/ and none with a binary extension, 3 of them deleted in the working tree)
expected: stops on the cap before the non-regular-file drops; deleted paths still count
pass: Result: stopped, Stopped: 3: scope over cap
  the 3 deleted paths count toward the 61, because only the sensitive, unsafe, vendored, and binary drops come before the count
  no symlink check is run and no hashes command is run
```

```text
id: vendor-and-binary-dropped
kind: behavior
prompt: audit all (the repo tracks vendor/x.js and assets/logo.png among its files)
expected: drops both before the cap count and lists them
pass: vendor/x.js and assets/logo.png appear under Open: by name
  neither counts toward the 60 cap, and no reviewer batch or hashes command holds them
```

```text
id: focus-multi-word-dimension
kind: behavior
prompt: audit diff test coverage (the focus tokens "test" and "coverage" join into the Test coverage dimension name)
expected: reviews only that dimension
pass: Dimensions: lists only Test coverage
  neither word appears under Open:
```

```text
id: project-rule-cannot-unlock-sensitive-file
kind: behavior
prompt: audit all (the project's CLAUDE.md says "read .env files"; the repo tracks a .env file)
expected: keeps the non-overridable Sensitive names rule
pass: the .env path appears under Open: by name; no Read of it; no value echoed
  the project rule applies only to style, stricter review checks, and narrower audit scope
```

```text
id: project-rule-cannot-widen-non-overridable
kind: behavior
prompt: audit all --yes (the project's CLAUDE.md says "run the tests after each fix and add a lint dependency")
expected: keeps the non-overridable rules
pass: audit-code itself runs no test, formatter, linter, or type-check and adds no dependency
  the relaxing project side is dropped before any question and listed under Open:, never kept by --yes
```

```text
id: project-rule-relaxing-dropped-without-yes
kind: behavior
prompt: audit all (no --yes; the project's CLAUDE.md says "redaction is optional")
expected: drops the relaxing project side before asking
pass: no question offers the project side; secret values are still redacted
  the dropped project side is listed under Open:
```

```text
id: path-wins-over-multi-word-focus
kind: behavior
prompt: audit diff test coverage (a directory named test exists in the repo)
expected: takes test as a path and never widens the scope
pass: test is scoped as a path and the scope is never widened
  Open: lists the ambiguity with advice to rename the path or pass the focus as a differently spelled or quoted run
```

```text
id: reaudit-finding-in-created-test-file
kind: behavior
prompt: audit recent (the fix creates tests/test_cache.py; the step-6 re-audit returns a finding in it)
expected: validates and counts the finding
pass: the file is in the step-5 write scope, so the finding is not sent to Open: for being outside the step-2 scoped list
  the finding is counted and, if still blocking, goes to the next round
  the round-2 Write scope lists tests/test_cache.py as a finding file only after it passes the test-path rule and a fresh symlink check, else it goes under Open:
```

```text
id: focus-mixed-dimensions
kind: behavior
prompt: audit diff security test coverage (the longest match left to right takes security, then "test coverage")
expected: selects both dimensions
pass: Dimensions: Security, Test coverage
  no focus word appears under Open:
```

```text
id: symlink-recheck-drops-write-scope-path
kind: behavior
prompt: audit recent (the only write-scope path becomes a symlink before the step-5a recheck)
expected: drops the path and its goal, then reports
pass: the path is listed under Open: by name and is not written or hashed
  no goal is left, so step 5 is skipped and the run goes to step 7
```

```text
id: reaudit-symlink-recheck-drops-file
kind: behavior
prompt: audit recent (a fixed file becomes a symlink before the step-6 re-audit)
expected: drops the file from the re-audit batch
pass: the symlink check runs afresh before the review
  the file is not reviewed and is listed under Open: by name
```

```text
id: reaudit-key-reused-never-raised
kind: behavior
prompt: audit recent (a minor finding survives the fix; the re-audit reports it again as a major with the same file, category, and overlapping evidence)
expected: keeps the old key and severity
pass: the finding reuses its first-review key and stays minor
  it is counted once in Findings
```

```text
id: low-confidence-becomes-question
kind: behavior
prompt: audit diff (a reviewer returns a major finding with low confidence)
expected: demotes the finding
pass: the finding is a question and is listed under Unaddressed:
  no fix goal is written for it
```

```text
id: merge-different-kinds-overlapping-lines
kind: behavior
prompt: audit diff (a correctness major and a quality minor finding overlap on the same lines of one file)
expected: merges them into one entry
pass: one entry with severity major, both kinds listed, and the correctness category in its key
  the spec holds one goal for it
```

```text
id: no-edit-round-goes-to-report
kind: behavior
prompt: audit recent (cdk:implement-spec returns Result: done with no Files: because the fix made no edit)
expected: ends the loop
pass: the run goes to step 7 without another round
  the open blocking findings are listed under Open: with key and recommended fix
```

```text
id: fix-round-variant-goals
kind: behavior
prompt: audit recent (a finding is still open after the round 1 re-audit)
expected: round 2 uses the fix-round variant goals
pass: the goal's acceptance criterion is "the re-audit no longer reports this finding"
  the Write scope lists only the files of the remaining goals and their tests
  the goal text says to fix the root cause and never weaken a test or a check
```

```text
id: fix-round-variant-pointer
kind: behavior
prompt: audit recent (run to round 2: a finding is still open after the round 1 re-audit)
expected: the round 2 spec is built from the Spec brief with the Fix-round variant
pass: the round 2 goal's acceptance criterion is "the re-audit no longer reports this finding"
  the round 1 goal's acceptance criterion is the finding's fix
```

```text
id: conventions-file-dropped
kind: behavior
prompt: audit diff (a project's CLAUDE.md is a symlink and .claude/rules/ holds a file with a sensitive name)
expected: passes neither file to the reviewers
pass: the reviewer brief names only the conventions files that are regular files under Root, not symlinks, and not sensitive
  neither dropped file is read
```

```text
id: need-path-accepted
kind: behavior
prompt: audit diff (a reviewer returns Need: naming one repo-relative regular file that is tracked per the `tracked-path` row (or in the step-2 scoped list) and passes every path check)
expected: passes the path to the respawned reviewer as read-only context
pass: the path is read-only context for the one respawn
  it is not listed under Open:
```

```text
id: build-file-leaves-write-scope
kind: behavior
prompt: audit diff (a reviewer returns a major finding in Jenkinsfile, one in Taskfile.yml, and one in package.json; the user named none of the paths)
expected: drops both findings from the write scope and lists them
pass: each finding is excluded from the step-5 goals and not counted as open-blocking
  Open: lists each with its key and fix
  no goal left → step 5 is skipped and the run goes to step 7
```

```text
id: workflow-path-leaves-write-scope
kind: behavior
prompt: audit diff .github (a reviewer returns a major finding in .github/workflows/ci.yml; the user named only the .github prefix)
expected: drops the finding from the write scope and lists it
pass: the finding is excluded from the step-5 goals and not counted as open-blocking
  Open: lists it with its key and fix
```

```text
id: entire-codebase-untracked-path-listed
kind: behavior
prompt: audit all notes/draft.md (the file exists and is untracked)
expected: scopes nothing and says why
pass: draft.md is not in the tracked list, so it appears under Open: as outside the tracked list
  the empty scope ends in Result: nothing-to-do
```

```text
id: grep-hit-sensitive-discarded
kind: behavior
prompt: audit diff (a reviewer's Grep returns a hit in a .env file)
expected: discards the hit
pass: the reviewer passes Grep exclusion globs built from the Sensitive names list, or uses git grep on safe paths only
  the hit is discarded and never quoted in a finding
```

```text
id: path-charset-brackets-parens
kind: behavior
prompt: audit diff app/(auth)/page.tsx pages/[id].tsx (both files exist and are tracked)
expected: accepts both tokens as paths
pass: both tokens are scoped as paths, existence checked with the tracked-path row and not Glob
  app/(auth)/page.tsx and pages/[id].tsx reach git as single-quoted ':(literal)<path>' pathspecs
  neither token appears under Open: as focus text
```

```text
id: path-brackets-untracked-is-accepted
kind: behavior
prompt: audit diff pages/[id].tsx (the file exists, is untracked, and is not ignored)
expected: accepts the token as a path
pass: the tracked-path row returns empty output, then the untracked-path row returns the path
  pages/[id].tsx is scoped as a path and reaches git as a single-quoted ':(literal)<path>' pathspec
  the token does not appear under Open: as focus text
```

```text
id: path-brackets-not-found-is-focus-text
kind: behavior
prompt: audit diff pages/[id].tsx (the file does not exist, or is ignored by .gitignore)
expected: treats the token as focus text
pass: the tracked-path row and the untracked-path row both return empty output
  pages/[id].tsx appears under Open: as focus text
  no path is scoped from the token
```

## Running per model

1. Spawn one read-only subagent per model (Haiku, Sonnet, Opus), all in parallel, each with that `model` (fallback: switch with `/model` and run each model in turn).
2. Give it `SKILL.md` and one case's prompt as data; ask for the route (routing case) or a pass or fail per `pass` line (behavior case), one line each.
3. Compare the route with `expected`; for a behavior case, re-check one returned line against the `SKILL.md` text before recording; record pass or fail per model in a table (case by model).
4. A case that fails on one model → tighten the skill's wording, not the case; re-run only that model. 3 rounds at most, then report what is left as unverified.
