"""Policy pins for the merge gates, the emergency merge, the late review, and the bundled description template."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
MARKER = "<!-- cdk-late-review -->"
HOSTS = ["github-pull-request", "gitlab-merge-request"]
SECTIONS = ["What and why", "Ticket", "How to test", "Risk and rollback", "Author checklist"]


def read(*parts: str) -> str:
    return ROOT.joinpath("skills", *parts).read_text(encoding="utf-8")


def section(text: str, heading: str) -> str:
    match = re.search(rf"^## {re.escape(heading)}\n([\s\S]*?)(?=^## |\Z)", text, re.MULTILINE)
    return match.group(1) if match else ""


@pytest.mark.parametrize("host", HOSTS)
class TestMergeGates:
    def test_a_failed_gate_stops_before_any_question_and_yes_never_skips_it(self, host):
        # Arrange
        skill_md = read(f"merge-{host}", "SKILL.md")
        stop = "`Result: stopped`, `Stopped: 4: merge gate failed`, before any question"
        # Act
        results = [
            stop in skill_md,
            bool(re.search(r"^- Merge gates \(safety stop, `--yes`[^)]*never skips? it\)", skill_md, re.MULTILINE)),
        ]
        # Assert
        assert results == [True, True]

    def test_lists_the_four_gates(self, host):
        # Arrange
        gates = section(read(f"merge-{host}", "references", "gates.md"), "Merge gates")
        # Act
        names = re.findall(r"^\| (Checks|Pipeline|Approval|Owners|Threads) \|", gates, re.MULTILINE)
        # Assert
        assert names == ["Checks" if host == HOSTS[0] else "Pipeline", "Approval", "Owners", "Threads"]

    def test_the_waiver_keeps_two_gates_and_never_comes_from_the_change_itself(self, host):
        # Arrange
        waiver = section(read(f"merge-{host}", "references", "gates.md"), "Approval waiver")
        # Act
        results = [
            "the checks and threads gates always apply" in waiver,
            "must not waive its own review" in waiver,
            "`rule-at-base`" in waiver,
        ]
        # Assert
        assert results == [True, True, True]

    def test_the_merge_and_review_skills_share_one_late_review_marker(self, host):
        # Arrange
        emergency = section(read(f"merge-{host}", "references", "gates.md"), "Emergency merge")
        resolve = read(f"review-{host}", "references", "resolve.md")
        # Act
        results = [emergency.count(MARKER), MARKER in section(resolve, "State rules")]
        # Assert
        assert results == [1, True]


@pytest.mark.parametrize("host", HOSTS)
class TestLateReview:
    def test_never_sends_an_approval_and_keeps_the_author_stop(self, host):
        # Arrange
        late = section(read(f"review-{host}", "references", "resolve.md"), "Late review")
        # Act
        results = ["The author stop still applies" in late, "always reported as `COMMENT`" in late]
        # Assert
        assert results == [True, True]


def test_a_late_github_re_review_submits_only_a_comment():
    # Arrange
    post = read("review-github-pull-request", "references", "post.md")
    rule = "A late review that is a re-review: `review-create` with any new thread, then `review-submit` as `COMMENT`"
    # Act
    found = rule in post
    # Assert
    assert found


@pytest.mark.parametrize("host", HOSTS)
class TestDescriptionTemplate:
    def test_ships_one_template_with_the_process_sections(self, host):
        # Arrange
        folder = ROOT / "skills" / f"open-{host}" / "assets" / "templates"
        # Act
        names = [path.name for path in folder.iterdir()]
        headings = re.findall(r"^## (.+)$", (folder / "default.md").read_text(encoding="utf-8"), re.MULTILINE)
        # Assert
        assert names == ["default.md"]
        assert headings == SECTIONS


def test_this_repo_waives_approval_for_its_solo_maintainer():
    # Arrange
    rule = (ROOT / ".claude" / "rules" / "git.md").read_text(encoding="utf-8")
    # Act
    match = re.search(r"^- Solo maintainer: merges need no approval and no owner approval", rule, re.MULTILINE)
    # Assert
    assert match
