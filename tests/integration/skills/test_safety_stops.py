import re
from functools import cache
from pathlib import Path

import pytest
from support import ROOT

SKILLS_DIR = ROOT / "skills"

# Each entry pins a refusal, a read or write limit, or a command grant that a rewording must not drop.
# Test ids come from the pattern text, so inserts and deletes keep them
# unless two patterns share their first five words.
STOPS = {
    "audit-code": [
        re.compile(r"Stopped: 4: file changed"),
        re.compile(r"^4\. \*\*Safety stop\.\*\*.*`--yes` never skips it", re.MULTILINE),
        re.compile(
            r"`needs input`, `no input`, `cannot interact`, or `write outside scope`, "
            r"or a `Result: cancelled`, becomes `Result: stopped`"
        ),
        re.compile(r"Stopped: 3: scope over cap"),
        re.compile(r"exactly one top-level `Write scope:` line"),
        re.compile(
            r"Bash\(git diff --name-only --diff-filter=d --end-of-options \*\) "
            r"Bash\(git diff --no-color --no-ext-diff --no-textconv --end-of-options \*\)"
        ),
        re.compile(r"\| `changed` \| `git diff --name-only --diff-filter=d --end-of-options <base>` \|"),
        re.compile(
            r"\| `diff` \| `git diff --no-color --no-ext-diff --no-textconv --end-of-options <base> -- "
            r"':\(literal\)<path>'` \|"
        ),
        re.compile(r"The `changed` and `diff` rows need Git 2\.24\+ for `--end-of-options`"),
        re.compile(
            r"allowed-tools: .*Bash\(git ls-files\) Bash\(git ls-files --others --exclude-standard\) "
            r"Bash\(git ls-files --deleted\) Bash\(git ls-files -s -- \*\) Bash\(test -L \*\)"
        ),
        re.compile(
            r"allowed-tools: .*Bash\(git ls-files -- \*\) "
            r"Bash\(git ls-files --others --exclude-standard -- \*\) Bash\(git diff --name-only"
        ),
        re.compile(
            r"No Read, Grep, Glob \(where the tool exists\), `git grep`, `git show`, or `git blame` "
            r"on a path whose name is sensitive per `commands\.md` `## Sensitive names`, matched case-insensitively; "
            r"pass Grep exclusion globs built from `commands\.md` `## Sensitive names`, which are best-effort "
            r"\(case-insensitive names need case-insensitive globs such as `git grep -i` with pathspec excludes, "
            r"or `\[Ee\]\[Nn\]\[Vv\]\*` globs\), "
            r"or use `git grep` on safe paths only, and discard and never quote a hit whose path is sensitive, "
            r"even one that slips through the globs; "
            r"this is an instruction to the reviewer, not an enforced control"
        ),
        re.compile(r"Inline fallback: walk the same checklist .*, with the same exclusion as the brief\."),
        re.compile(
            r"`Status: partial` or `blocked`, or a non-empty `Gaps:`, `Need:`, or `Question:`, "
            r"in a reviewer return → respawn that kind once for that batch, "
            r"then review inline only the batch paths missing from `Coverage:` or listed in `Gaps:`"
        ),
        re.compile(
            r"`Need:` paths are read-only context for the respawn: each must be a Safe read path "
            r"\(`commands\.md` `## Path and ref checks`\), "
            r"be tracked per the `tracked-path` row run on that path or be in the step-2 scoped list, "
            r"and not be under any dot-directory, "
            r"at most 10; any other path goes under `Open:`"
        ),
        re.compile(
            r"- Safe read path: repo-relative, passes the path check above, is not a sensitive name "
            r"\(`## Sensitive names`\), passes the symlink check \(the path and its ancestors\), "
            r"is a regular file under Root, and is never under `\.git/`\."
        ),
        re.compile(
            r"it drops any that is not a Safe read path \(`commands\.md` `## Path and ref checks`\); "
            r"it passes only the survivors"
        ),
        re.compile(
            r"with the spec from `briefs\.md` `## Spec brief` \(rounds 2 and 3: with `## Fix-round variant`\): "
            r"one goal per open finding key"
        ),
        re.compile(
            r"The other halts \(`cannot interact` without `--yes`, scope over cap, write outside scope\) "
            r"are stops, not safety stops\."
        ),
        re.compile(
            r"- Path: matches `\[A-Za-z0-9\._/@\+\(\)\\\[\\\]-\]`, has no `\.\.` segment, "
            r"starts with neither `/` nor `-`, and reaches git or `test -L` as one quoted argument"
        ),
        re.compile(
            r"- every path that ends in `/` \(a directory entry such as a nested git repository, "
            r"which `hashes` cannot hash\)"
        ),
        re.compile(
            r"any `critical`, `major`, or `minor` finding still open when the Output is printed, "
            r"including after a stop, for any reason \(no-edit round, cap stop, unapplied fix, round cap, stop\), "
            r"goes under `Open:` with its key and recommended fix"
        ),
        re.compile(
            r"The window between step 4's check and implement-spec's writes is accepted, because a hash re-check "
            r"after the return cannot tell the user's edit from the fix's own edit, and implement-spec's dirty-path "
            r"guard covers only paths outside the write scope\. After a step-5 fix that made an edit"
        ),
        re.compile(
            r"3c\. Validate and merge the findings \(`briefs\.md` `## Validation`\)\. Then run `hashes` on each "
            r"existing regular test file a finding names that passes the test-path checks of "
            r"`briefs\.md` `## Validation`, and add it to the path-to-hash table, so step 4 covers it"
        ),
        re.compile(r"and replace or add their table entries; list the skipped paths under `Open:`"),
        re.compile(r"A non-empty `show-prefix` output → `Result: stopped`, `Stopped: 1: run from the repository root`"),
        re.compile(r"\| `show-prefix` \| `git rev-parse --show-prefix` \| .*the output must be empty"),
        re.compile(
            r"- A token is a path when it names an existing repo file or directory "
            r"\(a directory is a prefix of its files\) found by Glob on exactly that literal name\."
        ),
        re.compile(r"- User tokens are never glob-expanded\."),
        re.compile(
            r"- A token holding `/` that matches no file or directory "
            r"is focus text and is listed under `Open:`\."
        ),
        re.compile(
            r"a path that fails the symlink check of `\$\{CLAUDE_SKILL_DIR\}/references/commands\.md` "
            r"`## Path and ref checks` \(run on every scoped path and, per `## Path and ref checks`, "
            r"its ancestor directories, after the path check\)"
        ),
        re.compile(
            r"\| `symlink-untracked` \| `test -L '<path>'` \| Optional; despite its name it runs on every "
            r"scoped path, tracked or untracked, and, per `## Path and ref checks`, on its ancestor directories, "
            r".*exit 1 is the normal not-a-symlink answer, "
            r"never a failure or a stop"
        ),
        re.compile(
            r"- Symlink check: a path fails it when it is a symlink \(`symlink-tracked` mode `120000`, "
            r"or `symlink-untracked` exit 0 on any scoped path, tracked or untracked\) "
            r"or when it sits under a symlinked ancestor directory"
        ),
        re.compile(
            r"Run the symlink rows on the path and on every ancestor directory up to Root; "
            r"a symlink at any of them fails the path"
        ),
        re.compile(
            r"`short-description` is at most 6 words of `problem` without its leading `\(Dimension\)` prefix, "
            r"in `\[a-z0-9-\]`\. Entries with the same key merge only when their problem text matches, "
            r"else the later one gets a `-2` suffix \(then `-3`\)"
            r".*a same-key merge takes the highest severity"
        ),
        re.compile(
            r"- Merge findings that share a key and a matching problem text into one entry listing every site, "
            r"per the finding key rule"
        ),
        re.compile(
            r"Location: passes the Safe read path check of `commands\.md` `## Path and ref checks` "
            r"\(a new file need not exist yet\) and is not under any dot-directory; "
            r"it is an existing file, or a new file in the same directory as a finding file"
        ),
        re.compile(
            r"never `__init__\.py`, `conftest\.py`, `setup\*`, `\*setup\*`, `support\*`, `globalSetup\*`, "
            r"or a shell or batch extension \(`\.sh \.bash \.zsh \.ps1 \.bat \.cmd`\), "
            r"for existing and new files alike"
        ),
        re.compile(
            r"any path under `node_modules/` or `vendor/` fails\. "
            r"A failing path goes under `Open:` and is dropped from the write scope, with or without `--yes`"
        ),
        re.compile(
            r"- A finding file under a dot-directory is dropped from the write scope "
            r"unless the user named that path in the arguments"
        ),
        re.compile(r"it is excluded from the step-5 goals and not counted as open-blocking for steps 4 and 6"),
        re.compile(
            r"finding, not counting a finding dropped from the write scope \(`briefs\.md` `## Validation`\) → go"
        ),
        re.compile(
            r"Naming a dot-directory \(for example `\.github`\) in the arguments counts as naming every file under it"
        ),
        re.compile(r"Then count the rest: more than 60 goes to step 3a before any other check"),
        re.compile(
            r"- Read only a Safe read path \(`commands\.md` `## Path and ref checks`\) that is in the step-2 "
            r"scoped list, in the step-5 write scope, or tracked "
            r"\(run the `tracked-path` row on each caller or callee "
            r"before reading it; empty output means do not read it\); "
            r"a batch path under another dot-directory is readable; "
            r"a caller or callee under a dot-directory is not; "
            r"skip any caller or callee that is a symlink or whose realpath leaves Root"
        ),
        re.compile(
            r"The skill passes every path dropped by the step-2a symlink or gitlink checks, ancestors included, "
            r"as a deny list in the brief"
        ),
        re.compile(
            r"Exception: a `Gaps:` entry that names a skipped symlink or out-of-Root caller or callee "
            r"\(not a batch path\) goes under `Open:` and triggers no respawn and no inline read, "
            r"even when it is the only reason for `Status: partial`"
        ),
        re.compile(
            r"at most 30 lines; over the cap → drop `Open:` items from the end until 30 lines remain "
            r"including one `\+<k> more` item under `Open:`; `Files:`, `Result:`, and `Stopped:` always stay"
        ),
        re.compile(r"allowed-tools: .*Bash\(git hash-object --no-filters -- \*\)"),
        re.compile(r"\| `hashes` \| `git hash-object --no-filters -- '<path>'` \| One quoted `'<path>'` argument per"),
        re.compile(r"`\.yarnrc`, `pip\.conf`, `\.config/gh/hosts\.yml`"),
        re.compile(
            r"then redo step 2, asking at most once; still more than 60 files after that one narrowing ask, "
            r"under `--yes`, or when no one can reply → `Result: stopped`, `Stopped: 3: scope over cap`"
        ),
        re.compile(r"allowed-tools: .*Bash\(git merge-base HEAD \*\)"),
        re.compile(r"allowed-tools: .*Bash\(git symbolic-ref --short refs/remotes/origin/HEAD\)"),
        re.compile(
            r"After a step-5 fix that made an edit, add once per run one `Open:` item naming the union "
            r"of write-scope files and saying edits made during the fix are not detected, "
            r"so re-check them by hand; separate the files with `;`, never commas"
        ),
        re.compile(
            r"A write-scope or new test path that becomes a symlink between the 5a recheck "
            r"and implement-spec's writes is accepted too"
        ),
        re.compile(
            r"Run the symlink check of `\$\{CLAUDE_SKILL_DIR\}/references/commands\.md` `## Path and ref checks` "
            r"afresh \(no cached result\) on every write-scope path and its ancestor directories"
        ),
        re.compile(
            r"Within the single pass of step 2a, check each distinct ancestor directory once and reuse the result; "
            r"step 5 and step 6 run the check afresh, with no cached result"
        ),
        re.compile(
            r"The batch is the step-5 write-scope paths \(Root-relative\) that still exist as regular files "
            r"and pass the path rule of `\$\{CLAUDE_SKILL_DIR\}/references/commands\.md` `## Path and ref checks`, "
            r"never taken from implement-spec's returned text\. "
            r"Before the review, run the symlink check afresh \(no cached result\) on those files"
        ),
        re.compile(r"never on paths taken from implement-spec's returned text"),
        re.compile(
            r"Only an argument token with a segment that starts with `\.` \(for example `\.github`, `src/\.config`\) "
            r"names a dot-directory; `\.`, `\./`, and a non-dot parent such as `src` never do"
        ),
        re.compile(
            r"Validation replaces any secret value in `problem`, `impact`, `fix`, and `evidence` of every finding "
            r"with `<redacted>` before the Output is printed"
        ),
        re.compile(
            r"replace any secret value in `problem`, `impact`, `fix`, and `evidence` of every finding "
            r"with `<redacted>` \(keep the variable name and `file:line`\) "
            r"before it is counted, printed, or put in a spec"
        ),
        re.compile(
            r"Never read these, in any scope; list each by name under `Open:`: `\.env\*`.*`\*\.pem\*`.*"
            r"`\*credentials\*`.*`\*secret\*`.*and anything under `\.secrets/`\."
        ),
        re.compile(r"Over-dropping is the safe side; each dropped path is listed by name under `Open:`"),
        re.compile(
            r"A token that matches both a path and a dimension name becomes a path "
            r"and is listed under `Open:`"
        ),
        re.compile(
            r"Mark the top option as Recommended only when it leads the runner-up by more than 5 points; "
            r"else mark none and say \"close call\""
        ),
        re.compile(
            r"- A token is a path candidate only when it matches the `commands\.md` path charset "
            r"`\[A-Za-z0-9\._/@\+\(\)\\\[\\\]-\]` and has no `\.\.` segment, so a token containing "
            r"`\*`, `\?`, `\{` or `\}` \(or any other character outside it\) is focus text, "
            r"never a path, and is listed under `Open:`"
        ),
        re.compile(r"Pass `--yes` only when the user passed it\."),
        re.compile(r"Never echo a secret: name the file and line"),
        re.compile(r"is listed by name under `Open:` and never read, in every scope"),
        re.compile(r"Never commits, pushes, switches or creates a branch"),
        re.compile(r"a multi-segment entry matches by trailing path suffix"),
        re.compile(
            r"No user to reply \(headless\) and no `--yes` → write nothing, `Result: stopped`, "
            r"`Stopped: 1: cannot interact`"
        ),
        re.compile(r"headless without `--yes` → `Stopped: 1: cannot interact` before any score table is printed"),
        re.compile(
            r"Root `<none>`, or a non-zero exit of the `root` row → `Result: stopped`, "
            r"`Stopped: 1: not a git repository`"
        ),
        re.compile(
            r"- Ref: `<default-branch>` matches `\^origin/\[A-Za-z0-9\._/@\+-\]\+\$`, has no `\.\.` segment, "
            r"and does not start with `-`; else it is a failed optional lookup"
        ),
        re.compile(
            r"A return of exactly 30 findings puts \"possible truncation\" for that kind and batch under `Open:`"
        ),
        re.compile(
            r"Entries with the same key merge only when their problem text matches, "
            r"else the later one gets a `-2` suffix \(then `-3`\), so two different problems never share a key"
        ),
        re.compile(
            r"- `evidence` quotes the file at that line, compared before redaction; "
            r"else the finding becomes a `question`"
        ),
        re.compile(
            r"- The line falls inside a diff hunk of its file, or inside an untracked file; "
            r"else it goes under `Open:`"
        ),
        re.compile(
            r"Open: scope not stated: took recent changes; pass a scope word to choose, "
            r"write-scope files src/cache\.py; src/api\.py; tests/test_cache\.py: "
            r"edits made during the fix are not detected; re-check them by hand"
        ),
        re.compile(
            r"match left to right the longest full dimension name that equals a contiguous run of focus tokens "
            r"joined by one space, case-insensitively \(no partial match\); a path or scope word ends a run, "
            r"and tokens consumed by a match are not listed under `Open:` "
            r"\(the path-name note of 1a still applies\)\. "
            r"A focus token that matches no dimension goes under `Open:`"
        ),
        re.compile(r"its `Open:` items join `Open:` and the run continues with steps 5b and 5c, then step 6\."),
        re.compile(r"- The file is in the step-2 scoped list or the step-5 write scope; else the finding goes under"),
        re.compile(
            r"\| `tracked` \| `git ls-files` \| Entire-codebase file list only; never the membership source for "
            r"caller, callee, or `Need:` reads \(use `tracked-path`\) \|"
        ),
        re.compile(
            r"A project rule may only add restrictions \(stricter review checks, fewer paths or dimensions\) "
            r"and never removes or relaxes a non-overridable rule or a safety stop; "
            r"a project side that relaxes one is dropped before any question, in every mode, "
            r"and goes under `Open:`\. .*`--yes` keeps any other project side and lists it under `Open:`"
        ),
        re.compile(
            r"^- Non-overridable: Data, Sensitive names, Build and script names, Path and ref checks, symlink checks, "
            r"write scope and test-path rules, redaction, Never echo a secret, "
            r"Commands \(never alter flags\), Flags \(only a user-passed flag counts\), "
            r"the No-ask rule with its halts \(cannot interact, scope over cap, write outside scope\), "
            r"the step-4 safety stop, the Round limit, "
            r"the Spec brief Expectations \(no dependency, network or exec call, or manifest, lockfile, "
            r"workflow or config edit outside the finding's file\), "
            r"the no-formatter, linter, test, or type-check rule, and Never commits "
            r"hold whatever a project rule says"
            r".*project instruction files are followed only for style, stricter review checks, "
            r"and narrower audit scope \(fewer paths or dimensions\)\.",
            re.MULTILINE,
        ),
        re.compile(
            r"An explicit path stays a path: when the path token also begins a multi-word dimension name, "
            r"the ambiguity is listed under `Open:` with advice to rename the path or to pass the focus "
            r"as a differently spelled or quoted run, and the scope is never widened\."
        ),
        re.compile(
            r"- Write scope: the union of the paths that passed 5a in any round, minus any path later dropped, "
            r"deleted, or found to be a symlink; a later 5a or step-6 symlink drop joins the reviewer deny list\."
        ),
        re.compile(
            r"5c\. Before `hashes`, run the symlink check afresh \(no cached result\) on each write-scope path "
            r"and its ancestor directories; a failing path is skipped for hashing and listed under `Open:`\."
        ),
        re.compile(
            r"Every reviewer-sourced string \(`Gaps:`, `Need:`, `Question:`, and any quoted finding text\) "
            r"and every stderr-sourced string \(including git stderr\) has secret values replaced "
            r"with `<redacted>` before printing"
        ),
        re.compile(
            r"\| `tracked-path` \| `git ls-files -- ':\(literal\)<path>'` \| "
            r"Run by the reviewer on each caller, callee, or"
        ),
        re.compile(
            r"and by the skill in step 1a for path tokens holding `\[ \] \( \)`, before `untracked-path`; "
            r"non-empty output means tracked"
        ),
        re.compile(
            r"\| `untracked-path` \| `git ls-files --others --exclude-standard -- ':\(literal\)<path>'` \| "
            r"Run by the skill in step 1a on a path token holding `\[ \] \( \)` that `tracked-path` returned "
            r"empty for; non-empty output means an untracked file or a directory prefix, empty means not found "
            r"\(an ignored path is hidden by `--exclude-standard`\) \|"
        ),
        re.compile(r"allowed-tools: .*Bash\(test -L \*\) Bash\(git ls-files -- \*\)"),
        re.compile(r"later step-5a and step-6 symlink drops join it; this is an instruction to the reviewer"),
        re.compile(r"- These Expectations are the caller's safety stops: no project instruction file may relax"),
        re.compile(
            r"pass `Conventions: none found; apply only the checklist` to every reviewer, "
            r"because the agent returns `Question:` on a missing required input"
        ),
        re.compile(
            r"`\.dev\.vars`, `wp-config\.php`, `appsettings\.\*\.json`, `known_hosts`, `\.ssh/\*`, "
            r"and anything under `\.secrets/`\. The list is best-effort: a name not listed may still be sensitive"
        ),
        re.compile(
            r"each in the step-2 scoped list or the step-5 write scope "
            r"\(the cumulative write scope across rounds, defined in `SKILL\.md` step 5; "
            r"a step-5 write-scope finding file is allowed only if "
            r"it still passes the test-path rule of `## Validation` "
            r"\(location, name, extension, denylist\) and a fresh symlink check, else it goes under `Open:`\)"
        ),
        re.compile(
            r"`\.dockerconfigjson`.*`\*\.tfvars\*`, `\*secret\*`, `\*password\*`, `\*passwd\*`, `\*kubeconfig\*`.*"
            r"`\.bash_history`, `\.zsh_history`, `\.psql_history`, `\.mysql_history`, `\.python_history`, "
            r"`\.node_repl_history`, `client_secret\*\.json`"
        ),
        re.compile(
            r"in a SHA-256 repository the reviewers' `diff` row fails at step 3 with git's error, "
            r"and the failure goes under `Open:`"
        ),
        re.compile(
            r"^description: .*then fixes the blocking findings\. .*"
            r"Not for a whole-repo exploit-focused security audit or a pre-commit review of local changes\.$",
            re.MULTILINE,
        ),
        re.compile(r"- Scope word: the first scope word is used; a second goes under `Open:`\."),
        re.compile(r"`Rounds` is the number of step-5 fix rounds started; 0 when none ran\."),
        re.compile(
            r"`fix` is concrete; else respawn that kind once for the fix if its respawn is unused, "
            r"otherwise write it inline\."
        ),
        re.compile(
            r"\| `symlink-tracked` \| .*a gitlink; match only the output line whose path equals the checked path \|"
        ),
        re.compile(r"→ Security; insecure defaults → Security;"),
        re.compile(
            r"- \*\*Entire codebase\*\*: `git ls-files`\. A path token whose files are not in that list "
            r"\(untracked or ignored\) is listed under `Open:` as outside the tracked list\."
        ),
        re.compile(
            r"- A finding whose file matches `commands\.md` `## Build and script names` is dropped from the write "
            r"scope unless the user named that exact path in the arguments; it is excluded from the step-5 goals "
            r"and not counted as open-blocking for steps 4 and 6, and goes under `Open:` with its key and fix\. "
            r"When no goal remains, step 5 is skipped and the run goes to step 7\."
        ),
        re.compile(
            r"never edit a manifest, lockfile, workflow, config, or a file on `commands\.md` "
            r"`## Build and script names` unless the finding is about that file, else record it under `Open:`"
        ),
        re.compile(
            r"## Build and script names\n\nA finding in one of these files stays out of the write scope "
            r"unless the user named that exact path in the arguments, "
            r"because a fix there runs on every build or install: `\*\.sh`, `\*\.bash`, `\*\.zsh`, `\*\.bat`, "
            r"`\*\.cmd`, `\*\.ps1`, `Makefile`, `GNUmakefile`, `justfile`, `Rakefile`, `package\.json`, "
            r"`setup\.py`, `setup\.cfg`, `pyproject\.toml`, `Dockerfile\*`, `Jenkinsfile`, `Gemfile`, "
            r"`\*\.gradle`, `\*\.gradle\.kts`, `pom\.xml`, `Cargo\.toml`, `build\.rs`, `CMakeLists\.txt`, "
            r"`tox\.ini`, `noxfile\.py`, "
            r"`\.pre-commit-config\.yaml`, `\.gitlab-ci\.yml`, `\*\.csproj`, `\*\.cmake`, `\*\.mk`, "
            r"`build\.sbt`, `Pipfile`, `Vagrantfile`, `Taskfile\*`, `conftest\.py`\. "
            r"The extension globs and the named files match the basename case-insensitively\. "
            r"Any path under `\.github/workflows/`, `\.husky/`, or `\.circleci/` stays out of the write scope "
            r"on the same terms, because those folders run on CI or on a git event; "
            r"naming a dot-directory prefix such as `\.github` does not unlock them, only the exact file path does\."
        ),
        re.compile(
            r"- Pathspec: every path argument is single-quoted as one argument "
            r"\(the whole pathspec for pathspec rows\), because the shell reads `\(` as syntax\. "
            r"Every row that takes a pathspec \(`tracked-path`, `untracked-path`, `symlink-tracked`, `diff`\) "
            r"sends each path as `':\(literal\)<path>'` after `--`, because git reads `\[id\]` in a pathspec "
            r"as a glob, while `hashes` and `symlink-untracked` take a plain file path and keep the raw path, "
            r"because a `:\(literal\)` prefix would break them\."
        ),
        re.compile(
            r"- A token that passed the path charset check below and holds any of `\[`, `\]`, `\(`, `\)` "
            r"is checked with the `tracked-path` row, then the `untracked-path` row, instead of "
            r"Glob \(non-empty output from either means a file or a directory prefix\), because Glob reads those "
            r"characters as pattern characters; every other token keeps Glob\."
        ),
        re.compile(
            r"- A token that both rows return empty for \(no such path, or an ignored one\) is not found "
            r"and becomes focus text under `Open:`\."
        ),
        re.compile(
            r"\| `symlink-tracked` \| `git ls-files -s -- ':\(literal\)<path>'` \| "
            r"One quoted `':\(literal\)<path>'` per path; mode `120000` marks"
        ),
        re.compile(
            r"with one quoted `':\(literal\)<path>'` per batch path \(read-only git only\), and judge only its hunks"
        ),
        re.compile(
            r"the shell and batch extensions overlap `commands\.md` `## Build and script names` on purpose; "
            r"defense in depth"
        ),
        re.compile(
            r"- Drop vendored and binary files, listed by name under `Open:` and not counted toward the 60 cap: "
            r"any path with a `vendor/` or `node_modules/` segment \(matched case-sensitively\), "
            r"and any path whose extension is on `commands\.md` `## Binary names`\. "
            r"When more than 10 dropped paths share one directory prefix, `Open:` lists the prefix and its count "
            r"\(for example `vendor/ \(1204 files\)`\) instead of every name; "
            r"the dropped paths still never reach a reviewer\."
        ),
        re.compile(
            r"- Cap: Then count the rest: more than 60 goes to step 3a before any other check; "
            r"the count is what is left after the vendored and binary drops and includes the paths dropped "
            r"later in this step \(deleted, gitlink, symlink, trailing `/`\), to bound the symlink checks\."
        ),
        re.compile(
            r"## Binary names\n\nDropped from the scope before the cap count and listed by name under `Open:`; "
            r"matched case-insensitively on the extension; the list is a best-effort minimum: "
            r"images `\.png \.jpg \.jpeg \.gif \.webp \.ico \.bmp`, "
            r"fonts `\.woff \.woff2 \.ttf \.otf \.eot`, archives `\.zip \.tar \.gz \.tgz \.bz2 \.xz \.7z \.jar`, "
            r"media and compiled files `\.mp4 \.mp3 \.wasm \.sqlite \.class \.pyc \.exe \.dll \.so \.dylib`, "
            r"and `\.pdf`\."
        ),
        re.compile(
            r"a changed scoped file refuses the fix, because the findings were judged on content that no longer "
            r"exists, and a fix could also overwrite the user's edit\."
        ),
    ],
    "build-docker-compose": [
        re.compile(r"Swarm stop: a Swarm stack request \(the one stop list is in `flow\.md` `## Pre-flight`\)"),
        re.compile(
            r"or the target compose file \(the one the input names, else the one being written, updated, "
            r"or reviewed; never a sibling `compose\.\*\.yaml`\) with a `deploy` placement or update key "
            r"\(`placement`, `update_config`, `rollback_config`\)"
        ),
        re.compile(r"`deploy\.resources` \(`limits`, `reservations`\) and `deploy\.replicas` alone are plain Compose"),
    ],
    "audit-code-security": [
        re.compile(r"Stopped: 1: run directory not ignored by git"),
        re.compile(r"1b\. Safety stop:.*never `--yes`-skipped"),
        re.compile(r"5a\.1\. Ask once, showing .*`Fix now`.*`--yes` takes `Report only`"),
    ],
    "merge-github-pull-request": [
        re.compile(r"Stop; report that it must be marked ready"),
        re.compile(r"Stop; report the conflicts; no bypass"),
        re.compile(r"Re-read `head\.sha`; changed since the facts → stop, never merge a different head"),
        re.compile(r"Bypass eligibility"),
        re.compile(r"--match-head-commit|expectedHeadSha"),
        re.compile(r"Stopped: 4: protected head branch would be deleted"),
    ],
    "merge-gitlab-merge-request": [
        re.compile(r"Stop; report that it must be marked ready"),
        re.compile(r"Stop; report the conflicts; no merge"),
        re.compile(r"Re-read the head SHA; changed since the facts → stop, never merge a different head"),
        re.compile(r"Bypass eligibility"),
    ],
    "rebase-onto": [
        re.compile(r"--force-with-lease=<branch>:<[^>]+>"),
        re.compile(r"--force-if-includes"),
        re.compile(r"Stopped: 1: protected branch"),
    ],
    "create-github-issue": [re.compile(r"Stopped: 3: duplicate #<n> not owned")],
    "create-gitlab-issue": [re.compile(r"Stopped: 3: duplicate #<iid> is not yours")],
    "setup-husky": [
        re.compile(
            r"another hook owner \(lefthook, pre-commit, `\.git/hooks` files\) or foreign `core\.hooksPath` "
            r"→ stop before any question"
        ),
        re.compile(
            r"another hook manager owns the hooks there: stop, list it under `Open:`, never change `core\.hooksPath`"
        ),
    ],
    "push-commits": [
        re.compile(r"Any commit whose `%G\?` is not `G` → `Stopped: 4: unsigned commit <hash>`"),
        re.compile(r"^when_to_use: 'Also for \"push my commits\".*rather than running git push", re.MULTILINE),
        re.compile(
            r"Print no force-push command or flag and no other way to overwrite the remote, "
            r"not even for the user to run"
        ),
    ],
    "commit-changes": [
        re.compile(
            r"^1\. \*\*Pre-flight\.\*\* .*`status` shows an unmerged entry, or `tree-status` reports a merge, rebase, "
            r"cherry-pick, or revert in progress → `Result: stopped`, `Stopped: 1: <operation> in progress`",
            re.MULTILINE,
        ),
        re.compile(
            r"^- Two paths from step 4, .*small = main thread, no subagent, no grouping questions "
            r"\(a question the project rules require is still asked, before any write \(step 8\), "
            r"under the `No-ask rule`\)",
            re.MULTILINE,
        ),
        re.compile(
            r"^ {3}3\. Per group: .*write the subject line only \(no body, footer, or attribution "
            r"such as `Co-Authored-By`\) to `<scratch>/msg`, then `commit`\.",
            re.MULTILINE,
        ),
        re.compile(r"`Stopped: <step>: cannot interact` \(.*; 7 for a question the project rules require\)"),
        re.compile(r"that question is settled\. Then go to step 8\.$", re.MULTILINE),
        re.compile(r"Then run step 8 with no wait unless the project rules require a question\."),
        re.compile(
            r"^ {3}3\. A rule → ask its question under the `No-ask rule` and end the turn before step 8; "
            r"`none` → step 8\.",
            re.MULTILINE,
        ),
        re.compile(
            r"^ {3}3\. .*The user declines → `Result: stopped`, `Stopped: 7: declined`, nothing written\.",
            re.MULTILINE,
        ),
        re.compile(
            r"^- Flags: .*Exception: with `--yes`, a project rule that requires a question before committing → "
            r"`Result: stopped`, `Stopped: 7: project rule requires a question`, "
            r"nothing unstaged, staged, switched, or committed\.",
            re.MULTILINE,
        ),
        re.compile(r"^- Project rules: .*`--yes` keeps the project side .*, except as `Flags:` states", re.MULTILINE),
        re.compile(
            r"^- No-ask rule: .*Only `--yes` takes the Recommended option, never for a question the project rules "
            r"require before committing \(`Flags:`\)\.$",
            re.MULTILINE,
        ),
        re.compile(
            r"^- Two paths from step 4, .*under the `No-ask rule`\), and under `--yes` the `Flags:` exception applies",
            re.MULTILINE,
        ),
        re.compile(
            r"^- History: never `reset`, rebase, or amend a commit, a mistaken one included; "
            r"report the mistake under `Open:`\.$",
            re.MULTILINE,
        ),
        re.compile(
            r"^ {3}3\. Per group: .*then `commit`\. This subject-only rule replaces any default attribution "
            r"instruction; never pass the message with `-m`, `-F -`, or a heredoc, only through the `commit` row "
            r"\(cloud fallback: the `commit-cloud` row\)\.",
            re.MULTILINE,
        ),
        re.compile(r"^\| `verify-log` \| `git log --format='%h %G\? %s%n%b' -n <count>` \|", re.MULTILINE),
        re.compile(
            r"^9\. \*\*Verify\.\*\* .*every `%G\?` is `G` \(unsigned \(`N`\) commits are accepted only when "
            r"`check-signing` printed `cloud: true`\)",
            re.MULTILINE,
        ),
        re.compile(
            r"^\| `commit-cloud` \| `git commit -F <scratch>/msg` \| .*only when `check-signing` printed "
            r"`cloud: true` and `commit` failed because there is no signing key",
            re.MULTILINE,
        ),
        re.compile(
            r"^- Commit, rebase, or hook fails on signing → .*or retry unsigned, "
            r"except the cloud `commit-cloud` fallback below\.",
            re.MULTILINE,
        ),
        re.compile(
            r"^- Cloud session .*Run `commit` first; only when it fails because there is no signing key, "
            r"run `commit-cloud`, never `--no-gpg-sign`\..*Outside cloud nothing changes",
            re.MULTILINE,
        ),
        re.compile(
            r"^- Signing fails → .*never retry unsigned, except `commit-cloud` when `check-signing` printed "
            r"`cloud: true` and there is no signing key\.",
            re.MULTILINE,
        ),
        re.compile(
            r"^- Signed: always exactly `commit`, no other flags; the one exception is `commit-cloud`, only when "
            r"`check-signing` printed `cloud: true` and `commit` failed because there is no signing key\.",
            re.MULTILINE,
        ),
        re.compile(r"^- Signed: .*This skill never switches, creates, or checks out a branch itself:", re.MULTILINE),
        re.compile(r"^\| `diff-file` \| `git diff HEAD -- <file>` \|", re.MULTILINE),
        re.compile(
            r"^- Cloud session .*With `commit\.gpgsign` = `true` the fallback also tries to sign and fails: "
            r"stop with its error line",
            re.MULTILINE,
        ),
        re.compile(r"A repo with no commits has no `HEAD`: return no `Split`, every group takes whole files\."),
        re.compile(r"In a repo with no commits `diff-file` fails: the inline task reads each new file instead"),
        re.compile(r"^\| `unstage-new` \| `git reset -q -- :/` \|", re.MULTILINE),
        re.compile(r"^ {3}1\. `staged-names` non-empty → `unstage` \(no commits yet: `unstage-new`\)\.", re.MULTILINE),
    ],
    "commit-push-changes": [
        re.compile(r"^1\. \*\*Check\.\*\* Run `git status --porcelain=v1 -uall --branch`\.", re.MULTILINE),
        re.compile(r"It prints only the `##` branch line → skip step 2, do not invoke `cdk:commit-changes`"),
        re.compile(r"`skipped \(no uncommitted changes\)` when step 1 found no uncommitted changes"),
        re.compile(r"Its `Result:` is `stopped` → do not push"),
        re.compile(
            r"^2\. \*\*Commit\.\*\* .*A request that names only some files or folders passes `paths: <those>` "
            r"in place of that text; .*step 3 still pushes every pending commit\.",
            re.MULTILINE,
        ),
        re.compile(
            r"^Done when .*\(which includes those outside the paths a narrowed request names\) are committed "
            r"and every pending commit is pushed",
            re.MULTILINE,
        ),
        re.compile(
            r"^ {3}- Staged-only \(even when every staged file is fully staged, because the commit skill unstages "
            r"everything and picks files anew\), part of a file, or unclear which files "
            r"\(an exclusion or topic that leaves no file "
            r"included, since an empty `paths:` would mean all changes\) → ask which files; with `--yes`, "
            r"or no one to reply → `Result: stopped`, `Stopped: 2: <why it cannot be narrowed to whole files>`, "
            r"nothing is committed or pushed, go to step 4\.",
            re.MULTILINE,
        ),
        re.compile(
            r"^- Flags: .*Exception to the recommended option and to `cannot interact`: a request that cannot be "
            r"narrowed to whole files \(step 2\) ends `Stopped: 2: <why it cannot be narrowed to whole files>` "
            r"with `--yes` or with no one to reply\.",
            re.MULTILINE,
        ),
    ],
    "upgrade-dependencies": [
        re.compile(r"`dirty-tree` not empty → stop \(commit or stash first\)"),
        re.compile(r"`Stopped: <step>: revert failed`, so nothing continues on a half-reverted tree"),
        re.compile(r"A failing `frozen-install` here → `Result: stopped`, `Stopped: 7: frozen-install failed`"),
        re.compile(
            r"at the step 7 baseline that outcome is `Result: stopped`, `Stopped: 7: baseline checks unreadable`"
        ),
    ],
    "address-open-items": [
        re.compile(r"First, before anything is edited, record `git status --porcelain=v1` as the baseline"),
        re.compile(
            r"In any implement-spec round, `Goals:` shows an unmet goal, `Verify:` is `not run`, "
            r"or `Verify:` has a new `fail` \(not pre-existing per round 1, Rules\), and no later round shows "
            r"that goal met or that check passing → no commit and no push"
        ),
        re.compile(
            r"Round 1 is the baseline reference: a `fail` is pre-existing only when round 1's implement-spec "
            r"`Open:` lists it as pre-existing"
        ),
        re.compile(r"Step 7 skipped, its `Commits:` empty or `none`, or `Result` not `done` → step 9"),
        re.compile(r"^6\. \*\*Tick\.\*\* A stop → step 9, nothing ticked\.", re.MULTILINE),
    ],
    "update-statusline": [
        re.compile(
            r"`~/\.claude/statusline\.py` exists \(check with Read\) → update that file, never copy the asset over it"
        ),
    ],
    "switch-branch": [
        re.compile(
            r"`Stop`, `--yes`, or a caller's `Switch only` → `Result: stopped`, "
            r"`Stopped: 5: unstaging would drop staged content`"
        ),
        re.compile(
            r"`status` shows a rebase, merge, cherry-pick, or revert in progress → `Result: stopped`, "
            r"`Stopped: 1: <operation> in progress`"
        ),
    ],
    "setup-spec-kit": [
        re.compile(
            r"files this skill did not create, which `--force` would overwrite: do not run `init-here`; "
            r"stop \(`Result: stopped`\)"
        ),
    ],
    "setup-nextjs-app": [
        re.compile(
            r"stops the run after `collisions` and before `move-files`, with `Result: stopped` "
            r"and `Stopped: 6: <manifest> collision`"
        ),
    ],
    "build-skill": [
        re.compile(r"cdk:audit-skill"),
        re.compile(
            r"^- Never delete unless .*\(`Result: stopped`, `Stopped: <step>: delete without git`\)"
            r".*`--yes` never skips this stop",
            re.MULTILINE,
        ),
    ],
    "build-format-lint-hooks": [
        re.compile(
            r"^- Safety stops: never remove or reorder an existing hook entry or the other work its script does "
            r"\(turning a lint warning into a block is allowed\), never add a dependency, "
            r"and never loosen a check",
            re.MULTILINE,
        ),
        re.compile(r"`Stopped: <step>: dependency <name> missing\|failed`; never write a hook inline"),
    ],
    "build-workflow-skill": [
        re.compile(r"^- The built skill never holds copied transcript text, secrets, or personal names", re.MULTILINE),
        re.compile(r"`Stopped: 7: dependency cdk:build-skill missing\|failed`; never build the skill inline"),
    ],
    "audit-skill": [
        re.compile(r"^- non-goals: every path outside the target, any edit to a `scripts\/` executable", re.MULTILINE),
        re.compile(
            r"^- Every fix to a target skill .*any edit to a `scripts\/` executable is out of scope", re.MULTILINE
        ),
    ],
}

STOP_CASES = [(name, pattern) for name, patterns in STOPS.items() for pattern in patterns]


def stop_ids(cases: list[tuple[str, re.Pattern[str]]]) -> list[str]:
    seen: dict[str, int] = {}
    ids = []
    for name, pattern in cases:
        words = re.findall(r"[a-z0-9]+", re.sub(r"\\.", " ", pattern.pattern).lower())[:5]
        slug = "-".join([name, *words])
        seen[slug] = seen.get(slug, 0) + 1
        ids.append(slug if seen[slug] == 1 else f"{slug}-{seen[slug]}")
    return ids


def files_under(directory: Path) -> list[Path]:
    return sorted(path for path in directory.rglob("*") if path.is_file())


@cache
def skill_text(name: str) -> str:
    evals = Path("references") / "evals.md"
    return "\n".join(
        file.read_text(encoding="utf-8")
        for file in files_under(SKILLS_DIR / name)
        if file.name.endswith(".md") and not str(file).endswith(str(evals))
    )


class TestSafetyStopsAreKept:
    @pytest.mark.parametrize(("name", "pattern"), STOP_CASES, ids=stop_ids(STOP_CASES))
    def test_keeps_stop(self, name, pattern):
        # Arrange
        text = skill_text(name)
        # Act
        found = pattern.search(text)
        # Assert
        assert found, f"{name} lost its stop: {pattern.pattern}"

    @pytest.mark.parametrize("name", ["audit-skill", "audit-subagent", "build-skill", "build-subagent"])
    def test_has_no_owned_flag_and_no_dirty_tracked_file_stop(self, name):
        # Arrange
        text = skill_text(name)
        # Act
        found = re.search(r"--owned|dirty tracked file", text) is not None
        # Assert
        assert found is False


class TestDeleteBranchesForceDelete:
    DIR = SKILLS_DIR / "delete-branches"

    def skill(self) -> str:
        return (self.DIR / "SKILL.md").read_text(encoding="utf-8")

    def commands(self) -> str:
        return (self.DIR / "references" / "commands.md").read_text(encoding="utf-8")

    def test_branch_d_appears_only_in_the_delete_local_force_row(self):
        # Arrange
        rows = [line for line in self.commands().split("\n") if re.search(r"branch -D", line)]
        # Act
        names = [line.split("|")[1].strip() for line in rows]
        # Assert
        assert names == ["`delete-local-force`"]

    def test_no_delete_branches_script_contains_a_d_token(self):
        # Arrange
        scripts = [file for file in files_under(self.DIR / "scripts") if file.name.endswith(".py")]
        # Act
        offenders = [
            file for file in scripts if re.search(r"(\A|['\"\s])-D(['\"\s]|\Z)", file.read_text(encoding="utf-8"))
        ]
        # Assert
        assert offenders == []

    def test_step_8_asks_force_delete_or_keep_before_forcing(self):
        # Arrange
        step = next(line for line in self.skill().split("\n") if line.startswith("8. **Delete local.**"))
        # Act
        asks = re.search(r"\*\*Force delete\*\* · \*\*Keep \(Recommended\)\*\*", step) is not None
        # Assert
        assert asks is True

    def test_yes_is_stated_as_never_force_deleting(self):
        # Arrange
        pattern = re.compile(r"never force-deletes")
        # Act
        stated = pattern.search(self.skill()) is not None
        # Assert
        assert stated is True

    def test_remote_force_mirror_no_verify_and_bare_f_stay_forbidden(self):
        # Arrange
        pattern = re.compile(r"Never remote `--force`")
        # Act
        forbidden = pattern.search(self.skill()) is not None
        # Assert
        assert forbidden is True

    def test_branch_d_stays_out_of_allowed_tools(self):
        # Arrange
        frontmatter = self.skill().split("\n---")[0]
        # Act
        allowed = re.search(r"branch -D", frontmatter) is not None
        # Assert
        assert allowed is False
