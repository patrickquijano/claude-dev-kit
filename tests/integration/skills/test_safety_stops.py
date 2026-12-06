import re
from pathlib import Path

import pytest
from support import ROOT

SKILLS_DIR = ROOT / "skills"

# Each entry is a fact stop that refuses without asking, or a write-scope limit; `--yes` never skips it.
# The audit-code-security entries pin step 1b's stop and step 5a.1's `--yes` default.
STOPS = {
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
