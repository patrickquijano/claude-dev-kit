import re

import pytest
from support import ROOT

SKILLS = ["audit-skill", "build-skill", "audit-subagent", "build-subagent", "review-code-changes"]


def skill_file(skill):
    return (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")


def skill_files(skill):
    directory = ROOT / "skills" / skill
    return ["SKILL.md", *(f"references/{path.name}" for path in sorted((directory / "references").iterdir()))]


class TestWriteDelegationPolicyAcrossAuditBuildAndReviewSkills:
    @pytest.mark.parametrize("skill", SKILLS)
    def test_never_names_rubric_improver_or_task_worker(self, skill):
        # Arrange
        directory = ROOT / "skills" / skill
        files = skill_files(skill)
        # Act
        offenders = [
            f for f in files if re.search(r"rubric-improver|task-worker", (directory / f).read_text(encoding="utf-8"))
        ]
        # Assert
        assert offenders == []

    # scoring-skills-policy covers the other four skills; review-code-changes is only checked here.
    def test_review_code_changes_names_implement_spec_and_no_planner_or_implementer(self):
        # Arrange
        skill = "review-code-changes"
        directory = ROOT / "skills" / skill
        files = skill_files(skill)
        # Act
        invokes = "cdk:implement-spec" in skill_file(skill)
        offenders = [
            f
            for f in files
            if re.search(
                r"cdk:implementation-planner|cdk:plan-implementer", (directory / f).read_text(encoding="utf-8")
            )
        ]
        # Assert
        assert invokes, "implement-spec not named"
        assert offenders == []


class TestReadmeAgentRowsListEachKindOrMode:
    def test_each_agent_that_declares_kind_or_mode_has_the_same_tokens_in_its_readme_row(self):
        # Arrange
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        names = []
        declared = {}
        for file in sorted((ROOT / "agents").iterdir()):
            if not file.name.endswith(".md"):
                continue
            step = re.search(r"^1\. .*$", file.read_text(encoding="utf-8"), re.MULTILINE)
            group = re.search(r"`(?:kind|mode)` \(([^)]*)\)", step.group(0)) if step else None
            if not group:
                continue
            name = file.name[: -len(".md")]
            names.append(name)
            declared[name] = sorted(re.findall(r"`([a-z-]+)`", group.group(1)))

        # Act
        def offends(name):
            line = next((entry for entry in readme.split("\n") if entry.startswith(f"| `cdk:{name}` ")), None)
            cell = line.split("|")[2] if line else ""
            listed = set()
            for group in re.findall(r"\(([^()]*)\)", cell):
                listed.update(re.findall(r"`([a-z-]+)`", group))
            return sorted(listed) != sorted(set(declared[name]))

        offenders = [name for name in names if offends(name)]
        # Assert
        # 10 agents declare kind or mode today; this stops a vacuous pass.
        assert len(names) >= 10, f"only {len(names)} agents declare kind or mode"
        assert offenders == []


class TestTaskWorkerIsRemoved:
    def test_agent_file_is_gone(self):
        # Arrange
        path = ROOT / "agents" / "task-worker.md"
        # Act
        exists = path.exists()
        # Assert
        assert exists is False
