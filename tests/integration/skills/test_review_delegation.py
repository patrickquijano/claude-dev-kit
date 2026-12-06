import re

import pytest
from support import ROOT

SKILLS = ["review-github-pull-request", "review-gitlab-merge-request"]
KINDS = ["intent", "correctness", "security", "quality", "sweep", "threads"]
SUBAGENT = "cdk:code-reviewer"
# Each file listed must name the subagent; the evals file is checked for task-worker only.
DELEGATING = [
    {"skill": "review-github-pull-request", "named": ["SKILL.md", "references/analyze.md", "references/threads.md"]},
    {"skill": "review-gitlab-merge-request", "named": ["SKILL.md", "references/analyze.md", "references/threads.md"]},
    {"skill": "review-code-changes", "named": ["SKILL.md", "references/review.md"]},
]
NAMED_CASES = [(entry["skill"], file) for entry in DELEGATING for file in entry["named"]]


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


AGENT = read("agents", "code-reviewer.md")


class TestSkillsDelegateToTheCodeReviewerSubagent:
    @pytest.mark.parametrize(("skill", "file"), NAMED_CASES, ids=[f"{skill} {file}" for skill, file in NAMED_CASES])
    def test_names_the_subagent(self, skill, file):
        # Arrange
        text = read("skills", skill, file)
        # Act
        found = SUBAGENT in text
        # Assert
        assert found, f"{SUBAGENT} not named"

    @pytest.mark.parametrize("entry", DELEGATING, ids=[entry["skill"] for entry in DELEGATING])
    def test_never_names_task_worker(self, entry):
        # Arrange
        pattern = re.compile(r"task-worker")
        # Act
        offenders = [
            f for f in [*entry["named"], "references/evals.md"] if pattern.search(read("skills", entry["skill"], f))
        ]
        # Assert
        assert offenders == []

    @pytest.mark.parametrize("skill", SKILLS)
    def test_analyze_spawns_every_area_kind(self, skill):
        # Arrange
        text = read("skills", skill, "references", "analyze.md")
        # Act
        missing = [k for k in KINDS if k != "threads" and f"`{k}`" not in text]
        # Assert
        assert missing == []

    @pytest.mark.parametrize("skill", SKILLS)
    def test_analyze_falls_back_to_the_full_diff_on_a_failed_compare(self, skill):
        # Arrange
        text = read("skills", skill, "references", "analyze.md")
        diff = "pr-diff" if skill == "review-github-pull-request" else "mr-diff"
        pattern = re.compile(
            r"When there is no last reviewed SHA or that compare fails .*use the full diff instead \(`"
            + diff
            + r"`\) and say so under `Open:`"
        )
        # Act
        fallback = pattern.search(text) is not None
        # Assert
        assert fallback, "full-diff fallback or Open note missing"

    @pytest.mark.parametrize("skill", SKILLS)
    def test_threads_spawns_kind_threads(self, skill):
        # Arrange
        text = read("skills", skill, "references", "threads.md")
        # Act
        kind = "kind `threads`" in text
        # Assert
        assert kind, "kind threads missing"

    def test_code_reviewer_tools_exclude_edit_and_write(self):
        # Arrange
        tools = [t.strip() for t in re.search(r"^tools:\s*(.+)$", AGENT, re.MULTILINE).group(1).split(",")]
        # Act
        writers = [t for t in tools if t in ["Edit", "Write", "NotebookEdit"]]
        # Assert
        assert writers == []

    def test_code_reviewer_lists_every_kind(self):
        # Arrange
        section = AGENT[AGENT.find("## Kinds") : AGENT.find("## Return")]
        # Act
        missing = [k for k in KINDS if f"### {k}" not in section]
        # Assert
        assert missing == []
