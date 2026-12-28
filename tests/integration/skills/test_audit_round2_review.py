"""Policy tests for the second-round review, changelog, and security-audit fixes."""

import re

import pytest
from support import ROOT

SKILLS = ROOT / "skills"
REVIEW_SKILLS = ["review-github-pull-request", "review-gitlab-merge-request"]


def read(*parts: str) -> str:
    return SKILLS.joinpath(*parts).read_text(encoding="utf-8")


PINS = {
    "gitlab-last-reviewed-sha-skips-fenced-blocks": (
        "review-gitlab-merge-request/references/threads.md",
        r"its last `Last reviewed SHA:` line outside any fenced block holds the last reviewed head\.",
    ),
    "release-candidates-row-names-calver": (
        "update-changelog/references/commands.md",
        (
            r"^\| `release-candidates` \|.*\| Patch, minor, major candidate versions as JSON; "
            r"a CalVer latest gets the next date version instead \|"
        ),
    ),
    "calver-comment-states-the-padding-rule": (
        "update-changelog/scripts/release_candidates.py",
        (
            r"^# `YYYY\.MM\[\.MICRO\]`: the month may be zero-padded, which SemVer forbids; the micro may not,\n"
            r"# as in create-github-release's tag parser\.$"
        ),
    ),
    "audit-marks-fixed-only-inside-the-write-scope": (
        "audit-code-security/SKILL.md",
        (
            r"^   - 5c\. Record `fix_status` per id from its result: `fixed` for a met goal whose regression-test "
            r"path is in the Write scope, `open` for the rest; update `findings\.json`\.$"
        ),
    ),
    "audit-open-items-mark-fixed-as-5c-does": (
        "audit-code-security/SKILL.md",
        r"^   - Record `fix_status` per id from its result \(as in 5c\) in `findings\.json`, then re-run `findings`\.$",
    ),
    "audit-trust-ask-skips-ci-and-hook-findings": (
        "audit-code-security/SKILL.md",
        r"Ask once, showing each confirmed finding outside CI and hook files with its `file:line`, `fix`, and ",
    ),
    "github-fix-step-takes-older-threads": (
        "review-github-pull-request/SKILL.md",
        r"take the ids of those posted in step 8, plus each older one judged Open and not disputed, or unjudged ",
    ),
    "gitlab-fix-step-takes-older-discussions": (
        "review-gitlab-merge-request/SKILL.md",
        r"take the ids of those posted in step 8, plus each older one judged Open and not disputed, or unjudged ",
    ),
    "gitlab-open-pages-start-at-one": (
        "open-gitlab-merge-request/references/commands.md",
        r"`<page>` starts at 1; repeat with the next one while a page returns 100 paths\.",
    ),
    "github-status-row": (
        "review-github-pull-request/references/commands.md",
        r"^\| `status` \| `git status --porcelain` \| Clean-tree check; empty = clean \| — \|$",
    ),
    "gitlab-status-row": (
        "review-gitlab-merge-request/references/commands.md",
        r"^\| `status` \| — \| `git status --porcelain` \| Clean-tree check; empty = clean \|$",
    ),
}


class TestRoundTwoPins:
    @pytest.mark.parametrize(("path", "pattern"), PINS.values(), ids=PINS.keys())
    def test_states_the_rule(self, path, pattern):
        # Arrange
        text = read(path)
        # Act
        found = re.search(pattern, text, re.MULTILINE)
        # Assert
        assert found, f"{path} lacks: {pattern}"

    @pytest.mark.parametrize("skill", REVIEW_SKILLS)
    def test_validates_a_secret_bearing_deletion_by_its_path_alone(self, skill):
        # Arrange
        text = read(skill, "references", "analyze.md")
        rule = (
            "For a secret-bearing deleted file the path alone is its evidence and counts as quoted: not `Unverified`, "
            "not downgraded for lack of a quote, and its removed lines are never quoted."
        )
        # Act
        found = re.search(rf"^- `evidence` quotes the head code .*{re.escape(rule)}$", text, re.MULTILINE)
        # Assert
        assert found, f"{skill} lacks the path-only exception"

    @pytest.mark.parametrize("skill", REVIEW_SKILLS)
    def test_deleted_file_evidence_line_excepts_secret_bearing_files(self, skill):
        # Arrange
        text = read(skill, "references", "analyze.md")
        # Act
        found = re.search(
            r"with its removed lines as `evidence` \(secret-bearing: the path only\)\.$", text, re.MULTILINE
        )
        # Assert
        assert found, f"{skill} still quotes removed lines unconditionally"

    @pytest.mark.parametrize("skill", REVIEW_SKILLS)
    def test_grants_the_clean_tree_check(self, skill):
        # Arrange
        text = read(skill, "SKILL.md")
        # Act
        found = re.search(r"^allowed-tools: .*Bash\(git status --porcelain\)", text, re.MULTILINE)
        # Assert
        assert found

    @pytest.mark.parametrize("skill", REVIEW_SKILLS)
    def test_fix_step_names_the_status_row(self, skill):
        # Arrange
        text = read(skill, "SKILL.md")
        # Act
        found = re.search(r"^ +- 8g\. .*, clean tree per `status`, head not protected\) → invoke ", text, re.MULTILINE)
        # Assert
        assert found
