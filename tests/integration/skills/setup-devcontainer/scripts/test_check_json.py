import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[5] / "skills" / "setup-devcontainer" / "scripts" / "check_json.py"


@pytest.fixture
def tree(tmp_path):
    root = tmp_path.resolve()
    project = root / "project"
    outside = root / "outside"
    project.mkdir()
    outside.mkdir()
    (project / "valid.json").write_text('{"name":"x"}', encoding="utf-8")
    (project / "invalid.json").write_text('{"secret": oops,}', encoding="utf-8")
    (outside / "valid.json").write_text('{"name":"x"}', encoding="utf-8")
    (project / "link.json").symlink_to(outside / "valid.json")
    return root, project, outside


def run(project, *args):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(project)}
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=15, env=env, check=False
    )


class TestCheckJsonCli:
    def test_exits_0_with_no_output_for_a_valid_file_inside_the_project(self, tree):
        # Arrange
        _root, project, _outside = tree
        # Act
        res = run(project, str(project / "valid.json"))
        # Assert
        assert (res.returncode, res.stderr) == (0, "")

    def test_exits_1_for_invalid_json_without_printing_its_contents(self, tree):
        # Arrange
        _root, project, _outside = tree
        # Act
        res = run(project, str(project / "invalid.json"))
        # Assert
        assert (res.returncode, "secret" in res.stderr) == (1, False)

    def test_exits_1_for_a_missing_file_inside_the_project(self, tree):
        # Arrange
        _root, project, _outside = tree
        # Act
        res = run(project, str(project / "missing.json"))
        # Assert
        assert res.returncode == 1

    def test_exits_1_not_2_for_a_missing_file_when_the_project_root_is_a_symlink(self, tree):
        # Arrange
        root, project, _outside = tree
        alias = root / "alias"
        alias.symlink_to(project)
        # Act
        res = run(alias, str(alias / "missing.json"))
        # Assert
        assert res.returncode == 1

    def test_exits_2_when_claude_project_dir_does_not_exist(self, tree):
        # Arrange
        root, _project, _outside = tree
        gone = root / "gone"
        # Act
        res = run(gone, str(gone / "x.json"))
        # Assert
        assert (res.returncode, "project directory not found" in res.stderr) == (2, True)

    def test_exits_2_for_a_relative_path(self, tree):
        # Arrange
        _root, project, _outside = tree
        # Act
        res = run(project, "valid.json")
        # Assert
        assert (res.returncode, "usage" in res.stderr) == (2, True)

    @pytest.mark.parametrize("file", ["/a b.json", "/../x.json", "/a;b.json", "/a$b.json", "/a'b.json"])
    def test_exits_2_with_usage_for_an_unsafe_path(self, tree, file):
        # Arrange
        _root, project, _outside = tree
        # Act
        res = run(project, f"{project}{file}")
        # Assert
        assert (res.returncode, "usage" in res.stderr) == (2, True)

    def test_exits_2_with_usage_when_no_argument_is_given(self, tree):
        # Arrange
        _root, project, _outside = tree
        # Act
        res = run(project)
        # Assert
        assert (res.returncode, "usage" in res.stderr) == (2, True)

    def test_exits_2_for_a_path_outside_the_project(self, tree):
        # Arrange
        _root, project, outside = tree
        # Act
        res = run(project, str(outside / "valid.json"))
        # Assert
        assert (res.returncode, "outside the project" in res.stderr) == (2, True)

    def test_exits_2_for_a_symlink_that_escapes_the_project(self, tree):
        # Arrange
        _root, project, _outside = tree
        # Act
        res = run(project, str(project / "link.json"))
        # Assert
        assert (res.returncode, "outside the project" in res.stderr) == (2, True)
