import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[5] / "skills" / "create-git-tag" / "scripts" / "changelog_tag.py"
CHANGELOG = "## [Unreleased]\n\n## [0.2.0] - 2026-05-01\n\n### Added\n- x\n\n## [0.1.0] - 2026-04-01\n- y\n"


def run(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, encoding="utf-8", timeout=15, check=False
    )


@pytest.fixture
def changelog(tmp_path):
    file = tmp_path / "CHANGELOG.md"
    file.write_text(CHANGELOG, encoding="utf-8")
    return file


class TestChangelogTagCli:
    def test_prints_the_release_json(self, changelog):
        # Arrange / Act
        res = run(str(changelog))
        # Assert
        assert res.returncode == 0
        assert json.loads(res.stdout) == {
            "ok": True,
            "version": "0.2.0",
            "tag": "v0.2.0",
            "message": "Release 0.2.0\n\n### Added\n- x",
        }

    def test_prints_the_raw_message_with_message(self, changelog):
        # Arrange / Act
        res = run("--message", str(changelog))
        # Assert
        assert res.returncode == 0
        assert res.stdout == "Release 0.2.0\n\n### Added\n- x\n"

    def test_exits_1_with_no_changelog_for_a_missing_file(self, tmp_path):
        # Arrange / Act
        res = run(str(tmp_path / "missing.md"))
        # Assert
        assert res.returncode == 1
        assert json.loads(res.stdout)["code"] == "no-changelog"

    def test_exits_1_with_no_dated_version(self, tmp_path):
        # Arrange
        only = tmp_path / "ONLY.md"
        only.write_text("## [Unreleased]\n- x\n", encoding="utf-8")
        # Act
        res = run(str(only))
        # Assert
        assert res.returncode == 1
        assert json.loads(res.stdout)["code"] == "no-dated-version"

    def test_exits_2_with_no_arguments(self):
        # Arrange / Act
        res = run()
        # Assert
        assert res.returncode == 2
