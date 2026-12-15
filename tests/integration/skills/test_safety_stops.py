import re
from pathlib import Path

import pytest
from support import ROOT

SKILLS_DIR = ROOT / "skills"

# Each entry is a fact stop that refuses without asking, or a write-scope limit; `--yes` never skips it.
# The audit-code entries pin step 4, step 3a, the single write-scope line, the mapping,
# the exact `git diff` and `git ls-files` grants and the `--end-of-options` rows, the trailing-`/` drop in step 2a,
# the open-when-printed rule, the accepted window before implement-spec's writes, the reviewer sensitive-name
# exclusion, and the partial-or-blocked reviewer return rule.
# They also pin the `Need:` path checks, the step 1 `show-prefix` stop, step 1a token semantics, the symlink check
# on every scoped path, the step 3c test-file hashes, the finding key and merge rule, the Validation test-path
# and dot-directory rules, and the `hash-object`, `merge-base`, and `symbolic-ref` allowed-tools grants.
# They also pin the `--yes` forwarding rule, the headless and not-a-repository stops, and the ref check.
# The audit-code-security entries pin step 1b's stop and step 5a.1's `--yes` default.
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
            r"\| `diff` \| `git diff --no-color --no-ext-diff --no-textconv --end-of-options <base> -- <paths>` \|"
        ),
        re.compile(r"The `changed` and `diff` rows need Git 2\.24\+ for `--end-of-options`"),
        re.compile(
            r"allowed-tools: .*Bash\(git ls-files\) Bash\(git ls-files --others --exclude-standard\) "
            r"Bash\(git ls-files --deleted\) Bash\(git ls-files -s -- \*\) Bash\(test -L \*\)"
        ),
        re.compile(
            r"No Read, Grep, Glob \(where the tool exists\), `git grep`, `git show`, or `git blame` "
            r"on a path whose name is sensitive per `commands\.md` `## Sensitive names`, matched case-insensitively; "
            r"a Grep hit from such a file is never opened; this is an instruction to the reviewer, "
            r"not an enforced control"
        ),
        re.compile(r"Inline fallback: walk the same checklist .*, with the same exclusion as the brief\."),
        re.compile(
            r"`Status: partial` or `blocked`, or a non-empty `Gaps:`, `Need:`, or `Question:` in a reviewer return "
            r"→ respawn that kind once for that batch in total "
            r"\(a second trigger on the same batch adds no respawn\), "
            r"then review inline only the batch paths missing from `Coverage:` or listed in `Gaps:`"
        ),
        re.compile(
            r"`Need:` paths are read-only context for the respawn: each must be repo-relative, "
            r"pass `commands\.md` `## Path and ref checks`, not be a sensitive name, "
            r"be in the `tracked` list or the step-2 scoped list, not be under `\.git/` or any dot-directory, "
            r"and pass the symlink check \(the `symlink-tracked` and `symlink-untracked` rows\) "
            r"on the path and on every ancestor directory up to Root, as `## Validation` does for test paths, "
            r"at most 10; any other path goes under `Open:`"
        ),
        re.compile(
            r"- Path: matches `\[A-Za-z0-9\._/@\+-\]`, has no `\.\.` segment, "
            r"starts with neither `/` nor `-`, and reaches git or `test -L` as one quoted argument"
        ),
        re.compile(
            r"and every path that ends in `/` \(a directory entry such as a nested git repository, "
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
            r"guard covers only paths outside the write scope\. After every step-5 fix"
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
            r"A token is a path when it names an existing repo file or directory "
            r"\(a directory is a prefix of its files\) found by Glob on exactly that literal name; "
            r"user tokens are never glob-expanded; a token holding `/` that matches no file or directory "
            r"is focus text and is listed under `Open:`"
        ),
        re.compile(
            r"`symlink-untracked` exit 0, which runs once on every scoped path, tracked or untracked, "
            r"after the path check\)"
        ),
        re.compile(
            r"\| `symlink-untracked` \| `test -L <path>` \| Optional; despite its name it runs once on every "
            r"scoped path, tracked or untracked, .*exit 1 is the normal not-a-symlink answer, "
            r"never a failure or a stop"
        ),
        re.compile(
            r"`symlink-untracked` exit 0 on any scoped path, tracked or untracked\), "
            r"or that sits under a symlinked ancestor directory"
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
        re.compile(r"any path under `node_modules/` or `vendor/` fails\. Symlink check: run the symlink rows"),
        re.compile(
            r"on the path and on every ancestor directory up to Root, and a symlink at any of them fails it\. "
            r"A failing path goes under `Open:` and is dropped from the write scope"
        ),
        re.compile(
            r"- A finding file under a dot-directory is dropped from the write scope "
            r"unless the user named that path in the arguments"
        ),
        re.compile(r"Bash\(git hash-object -- \*\)"),
        re.compile(r"Bash\(git merge-base HEAD \*\)"),
        re.compile(r"Bash\(git symbolic-ref --short refs/remotes/origin/HEAD\)"),
        re.compile(
            r"After every step-5 fix run without `--yes`, add one `Open:` item naming the write-scope files "
            r"and saying edits made during the fix are not detected, so re-check them by hand"
        ),
        re.compile(r"Pass `--yes` only when the user passed it\."),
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
    ],
    "audit-code-security": [
        re.compile(r"Stopped: 1: run directory not ignored by git"),
        re.compile(r"1b\. Safety stop:.*never `--yes`-skipped"),
        re.compile(r"5a\.1\. Ask once, showing .*`Fix now`.*`--yes` takes `Report only`"),
    ],
    "merge-github-pull-request": [
        re.compile(r"draft", re.IGNORECASE),
        re.compile(r"conflict", re.IGNORECASE),
        re.compile(r"head.*(changed|moved)", re.IGNORECASE),
        re.compile(r"Bypass eligibility"),
        re.compile(r"--match-head-commit|expectedHeadSha"),
    ],
    "merge-gitlab-merge-request": [
        re.compile(r"draft", re.IGNORECASE),
        re.compile(r"conflict", re.IGNORECASE),
        re.compile(r"head.*(changed|moved)", re.IGNORECASE),
        re.compile(r"Bypass eligibility"),
    ],
    "rebase-onto": [
        re.compile(r"--force-with-lease=<branch>:<[^>]+>"),
        re.compile(r"--force-if-includes"),
        re.compile(r"Stopped: 1: protected branch"),
    ],
    "create-github-issue": [re.compile(r"Stopped: 3: duplicate #<n> not owned")],
    "create-gitlab-issue": [re.compile(r"Stopped: 3: duplicate #<iid> is not yours")],
    "setup-husky": [re.compile(r"foreign|another tool", re.IGNORECASE), re.compile(r"core\.hooksPath")],
    "push-commits": [re.compile(r"unsigned", re.IGNORECASE)],
    "upgrade-dependencies": [re.compile(r"dirty|uncommitted", re.IGNORECASE)],
    "build-skill": [
        re.compile(r"cdk:audit-skill"),
        re.compile(
            r"^- Never delete unless .*\(`Result: stopped`, `Stopped: <step>: delete without git`\)"
            r".*`--yes` never skips this stop",
            re.MULTILINE,
        ),
    ],
    "audit-skill": [
        re.compile(r"^- non-goals: every path outside the target, any edit to a `scripts\/` executable", re.MULTILINE),
        re.compile(
            r"^- Every fix to a target skill .*any edit to a `scripts\/` executable is out of scope", re.MULTILINE
        ),
    ],
}

STOP_CASES = [(name, pattern) for name, patterns in STOPS.items() for pattern in patterns]


def files_under(directory: Path) -> list[Path]:
    return sorted(path for path in directory.rglob("*") if path.is_file())


def skill_text(name: str) -> str:
    evals = Path("references") / "evals.md"
    return "\n".join(
        file.read_text(encoding="utf-8")
        for file in files_under(SKILLS_DIR / name)
        if file.name.endswith(".md") and not str(file).endswith(str(evals))
    )


class TestSafetyStopsAreKept:
    @pytest.mark.parametrize(
        ("name", "pattern"), STOP_CASES, ids=[f"{name} keeps {pattern.pattern}" for name, pattern in STOP_CASES]
    )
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
