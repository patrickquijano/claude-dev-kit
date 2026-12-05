import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[5]
SCRIPT = ROOT / "skills/build-skill/scripts/validate_skill.py"

OUTPUT = "## Output\n\n```text\nResult: done\n```\n"
FILES = "## Files\n\n- For rules, see `${CLAUDE_SKILL_DIR}/references/rules.md`.\n\n"


def run(*args, script=SCRIPT):
    return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True, timeout=30, check=False)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def skills(tmp_path):
    write(
        tmp_path / "review-code/SKILL.md",
        f"---\nname: review-code\ndescription: Reviews code. Use when asked.\n---\n\n# Review\n\n{FILES}{OUTPUT}",
    )
    write(tmp_path / "review-code/references/rules.md", "# Rules\n")
    write(
        tmp_path / "code-reviewer/SKILL.md",
        "---\nname: code-reviewer\ndescription: x\ncolour: red\n---\n\n- A: !`git status`\n",
    )
    write(tmp_path / "code-reviewer/orphan.md", "x\n")
    write(
        tmp_path / "link-other/SKILL.md",
        "---\nname: link-other\ndescription: Links out. Use when asked.\n---\n\n"
        f"## Files\n\n- See `${{CLAUDE_SKILL_DIR}}/../other/x.md`.\n\n{OUTPUT}",
    )
    write(
        tmp_path / "call-other/SKILL.md",
        f"---\nname: call-other\ndescription: Calls out. Use when asked.\n---\n\nNext: `/other:skill`.\n\n{OUTPUT}",
    )
    write(
        tmp_path / "dot-files/SKILL.md",
        f"---\nname: dot-files\ndescription: Checks dotfiles. Use when asked.\n---\n\n{OUTPUT}",
    )
    write(tmp_path / "dot-files/.DS_Store", "x\n")
    write(tmp_path / "dot-files/.env", "x\n")
    write(tmp_path / "review-code/scripts/__pycache__/tool.cpython-313.pyc", "x\n")
    return tmp_path


class TestValidateSkillCli:
    def test_exits_1_with_skill_reference_for_a_skill_command_on_a_next_line(self, skills):
        # Arrange
        directory = skills / "call-other"
        # Act
        result = run(str(directory), "--kind", "task")
        # Assert
        assert result.returncode == 1
        assert any(e["id"] == "skill-reference" for e in json.loads(result.stdout)["errors"])

    def test_flags_env_but_ignores_ds_store(self, skills):
        # Arrange
        directory = skills / "dot-files"
        # Act
        result = run(str(directory), "--kind", "task")
        report = json.loads(result.stdout)
        # Assert
        assert result.returncode == 1
        assert [e["file"] for e in report["errors"] if e["id"] == "dotfile"] == [".env"]
        assert not any(f["file"] == ".DS_Store" for f in [*report["errors"], *report["warnings"]])

    def test_exits_0_with_ok_true_for_a_valid_skill(self, skills):
        # Arrange
        directory = skills / "review-code"
        # Act
        result = run(str(directory), "--kind", "task")
        # Assert
        assert (result.returncode, json.loads(result.stdout)["ok"]) == (0, True)

    def test_ignores_python_bytecode_in_a_scripts_directory(self, skills):
        # Arrange
        directory = skills / "review-code"
        write(directory / "scripts/tool.py", "x = 1\n")
        write(
            directory / "SKILL.md",
            (directory / "SKILL.md").read_text(encoding="utf-8") + "\n- See `${CLAUDE_SKILL_DIR}/scripts/tool.py`.\n",
        )
        # Act
        result = run(str(directory), "--kind", "task")
        # Assert
        assert not any("__pycache__" in f["file"] for f in json.loads(result.stdout)["errors"])

    def test_exits_1_listing_the_broken_skill_findings(self, skills):
        # Arrange
        directory = skills / "code-reviewer"
        # Act
        result = run(str(directory))
        report = json.loads(result.stdout)
        # Assert
        assert result.returncode == 1
        assert sorted(e["id"] for e in report["errors"]) == [
            "injection-fallback",
            "layout",
            "navigation-missing",
            "orphan",
            "unknown-field",
        ]
        assert [w["id"] for w in report["warnings"]] == ["name-actor"]

    def test_exits_1_with_link_outside_for_a_link_into_another_skill(self, skills):
        # Arrange
        directory = skills / "link-other"
        # Act
        result = run(str(directory), "--kind", "task")
        report = json.loads(result.stdout)
        # Assert
        assert result.returncode == 1
        assert [e["id"] for e in report["errors"]] == ["link-outside"]

    def test_exits_2_on_bad_usage(self):
        # Arrange / Act
        result = run("--kind", "nope")
        # Assert
        assert result.returncode == 2
        assert "usage" in result.stderr

    def test_exits_2_when_the_directory_does_not_exist(self, tmp_path):
        # Arrange / Act
        result = run(str(tmp_path / "missing"))
        # Assert
        assert result.returncode == 2
        assert "not found" in result.stderr

    def test_reports_no_time_sensitive_finding_for_draft_prompt_and_build_subagent(self):
        # Arrange
        dirs = [ROOT / "skills/draft-prompt", ROOT / "skills/build-subagent"]
        # Act
        reports = [json.loads(run(str(d), "--kind", "task").stdout) for d in dirs]
        # Assert
        found = [f["id"] for r in reports for f in [*r["errors"], *r["warnings"]]]
        assert "time-sensitive" not in found

    def test_exits_0_when_run_on_build_skill_itself(self):
        # Arrange
        directory = ROOT / "skills/build-skill"
        # Act
        result = run(str(directory), "--kind", "task")
        # Assert
        assert result.returncode == 0, result.stdout


class TestValidateSkillCliThroughASymlink:
    @pytest.fixture
    def linked(self, tmp_path, skills):
        link = tmp_path / "link.py"
        link.symlink_to(SCRIPT)
        return link, skills / "review-code"

    def test_runs_and_reports_ok_for_a_valid_skill_when_started_via_a_symlink(self, linked):
        # Arrange
        link, directory = linked
        # Act
        result = run(str(directory), script=link)
        # Assert
        assert (result.returncode, json.loads(result.stdout)["ok"]) == (0, True)

    def test_exits_2_with_a_usage_error_when_started_via_a_symlink_without_a_path(self, linked):
        # Arrange
        link, _ = linked
        # Act
        result = run(script=link)
        # Assert
        assert result.returncode == 2
        assert "usage" in result.stderr
