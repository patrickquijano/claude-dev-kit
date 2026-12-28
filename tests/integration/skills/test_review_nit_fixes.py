"""Policy tests for the non-blocking review items in the skill texts."""

import re

import pytest
from support import ROOT

SKILLS = ROOT / "skills"
HAND_OFF = (
    "- `cdk:implement-spec`'s `Output` is a return value, not the end of this run: go on with what follows that "
    "call in the same turn, because "
)

PINS = {
    "audit-never-fix-list": (
        "audit-code-security/SKILL.md",
        "`.claude/hooks/`, `.github/actions/`, `.gitlab/ci/`, `.claude/settings.json`) is never fixed here",
    ),
    "project-items-titles-through-issue-edit": (
        "manage-github-project-items/SKILL.md",
        "Titles, issue types, assignees, labels, and milestones go through `gh issue edit` on a linked issue",
    ),
    "cookbook-read-back-may-prompt": (
        "manage-github-project-items/references/command-cookbook.md",
        "The `gh api graphql` read-back is not pre-approved, so it may prompt.",
    ),
    "gitlab-ci-rust-major-minor": (
        "build-gitlab-ci/references/image-resolution.md",
        "major.minor for Python, Ruby, Go, PHP, and Rust;",
    ),
    "compose-review-missing-named-file": (
        "build-docker-compose/references/flow.md",
        "In review mode a missing named compose file is instead `Result: stopped`, `Stopped: 1: path not found`.",
    ),
    "swarm-review-missing-named-file": (
        "build-docker-swarm-compose/references/flow.md",
        "In review mode a missing named stack file is instead `Result: stopped`, `Stopped: 1: path not found`.",
    ),
    "compose-goes-on-after-implement-spec": (
        "build-docker-compose/SKILL.md",
        HAND_OFF + "validation, the practices review, and this skill's report still follow.",
    ),
    "swarm-goes-on-after-implement-spec": (
        "build-docker-swarm-compose/SKILL.md",
        HAND_OFF + "validation, the practices review, and this skill's report still follow.",
    ),
    "dockerfile-goes-on-after-implement-spec": (
        "build-dockerfile/SKILL.md",
        HAND_OFF + "verification and this skill's report still follow.",
    ),
    "gitlab-ci-syntax-error-is-not-exempt": (
        "build-gitlab-ci/SKILL.md",
        (
            "That exempts semantic findings only: a syntax error on such a line that stops validation is listed "
            "under `Open:` and puts the new job under `Unverified:`"
        ),
    ),
    "gitlab-repo-tree-mcp-cursor": (
        "review-gitlab-merge-request/references/commands.md",
        "for the MCP result too, follow any next-page cursor until there is none;",
    ),
    "dockerfile-link-check-every-target": (
        "build-dockerfile/references/flow.md",
        (
            "Run `link-check` on every target; when it shows a link (`->`), run it on the `real-path` output too, "
            "quoted by the same rule (no such file there → dangling)."
        ),
    ),
}


def read(path: str) -> str:
    return (SKILLS / path).read_text(encoding="utf-8")


class TestReviewNitFixes:
    @pytest.mark.parametrize(("path", "sentence"), PINS.values(), ids=PINS.keys())
    def test_states_the_rule(self, path, sentence):
        # Arrange
        text = read(path)
        # Act
        found = sentence in text
        # Assert
        assert found, f"{path} lacks: {sentence}"

    def test_github_workflow_states_done_when_before_the_example(self):
        # Arrange
        text = read("build-github-workflow/SKILL.md")
        # Act
        order = re.findall(r"^(Done when|Example \()", text, flags=re.MULTILINE)
        # Assert
        assert order == ["Done when", "Example ("]

    def test_link_check_row_is_not_limited_to_a_real_path_failure(self):
        # Arrange
        text = read("build-dockerfile/references/commands.md")
        # Act
        found = "after `real-path` fails" in text
        # Assert
        assert found is False
