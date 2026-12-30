import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[5]
SKILLS = ["setup-formatters", "setup-linters"]


def script(skill):
    return ROOT / "skills" / skill / "scripts" / "file_types.py"


def run(skill, args):
    command = [sys.executable, str(script(skill)), *args]
    return subprocess.run(command, capture_output=True, text=True, timeout=60, check=False)


def git(cwd, *args):
    subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, timeout=60, check=True)


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q")
    (tmp_path / ".gitignore").write_text("dist/\n*.log\n", encoding="utf-8")
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / "out.js").write_text("", encoding="utf-8")
    (tmp_path / "debug.log").write_text("", encoding="utf-8")
    (tmp_path / "tracked.py").write_text("", encoding="utf-8")
    (tmp_path / "gone.rb").write_text("", encoding="utf-8")
    (tmp_path / "sp ace é.md").write_text("", encoding="utf-8")
    git(tmp_path, "add", "tracked.py", "gone.rb", "sp ace é.md")
    (tmp_path / "gone.rb").unlink()
    (tmp_path / "untracked.sh").write_text("", encoding="utf-8")
    (tmp_path / "link.py").symlink_to(tmp_path / "tracked.py")
    return tmp_path


@pytest.mark.parametrize("skill", SKILLS)
class TestFileTypesCli:
    def test_lists_tracked_and_untracked_files_but_no_ignored_one(self, skill, repo):
        # Arrange / Act
        result = run(skill, ["--root", str(repo)])
        # Assert
        out = json.loads(result.stdout)
        counts = {(group["kind"], group["key"]): group["count"] for group in out["groups"]}
        assert counts == {
            ("extension", "py"): 1,
            ("extension", "md"): 1,
            ("extension", "sh"): 1,
            ("name", ".gitignore"): 1,
            ("skipped", "symlink, submodule, or deleted"): 2,
        }
        assert out["total"] == 6

    def test_skips_untracked_packages_but_counts_tracked_ones(self, skill, tmp_path):
        # Arrange
        git(tmp_path, "init", "-q")
        for path in [
            "node_modules/a/index.js",
            "vendor/autoload.php",
            "vendor/lib/kept.php",
            "vendor/lib/new.php",
            "web/vendor/widget/a.js",
            "vendor.js",
        ]:
            (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / path).write_text("", encoding="utf-8")
        git(tmp_path, "add", "vendor/lib/kept.php")
        # Act
        result = run(skill, ["--root", str(tmp_path)])
        # Assert
        out = json.loads(result.stdout)
        counts = {(group["kind"], group["key"]): group["count"] for group in out["groups"]}
        assert counts == {
            ("extension", "js"): 2,
            ("extension", "php"): 1,
            ("skipped", "untracked installed package"): 3,
        }
        assert out["total"] == 6

    def test_exits_1_with_one_line_outside_a_git_repo(self, skill, tmp_path):
        # Arrange / Act
        result = run(skill, ["--root", str(tmp_path)])
        # Assert
        assert (result.returncode, result.stdout) == (1, "")
        assert result.stderr.startswith("file-types: ")
        assert len(result.stderr.splitlines()) == 1

    def test_exits_2_with_a_usage_line_for_a_relative_root(self, skill):
        # Arrange / Act
        result = run(skill, ["--root", "rel"])
        # Assert
        assert (result.returncode, result.stdout) == (2, "")
        assert result.stderr.startswith("usage: file_types.py ")


class TestFileTypesCopies:
    def test_are_byte_identical_in_both_skills(self):
        # Arrange / Act
        copies = {script(skill).read_bytes() for skill in SKILLS}
        # Assert
        assert len(copies) == 1
