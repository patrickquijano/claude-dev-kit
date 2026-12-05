import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[5]
SCRIPT = ROOT / "skills/build-gitlab-ci/scripts/lint_ci.py"


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "repo/.gitlab/ci").mkdir(parents=True)
    (tmp_path / "bin").mkdir()
    (tmp_path / "repo/.gitlab-ci.yml").write_text(
        "stages:\n  - test\ninclude:\n  - local: '/.gitlab/ci/*.gitlab-ci.yml'\n", encoding="utf-8"
    )
    (tmp_path / "repo/.gitlab/ci/unit-test.gitlab-ci.yml").write_text(
        "---\nunit-test:\n  stage: test\n  script:\n    - true\n", encoding="utf-8"
    )
    return tmp_path


def stub(directory, name, body):
    path = directory / "bin" / name
    path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    path.chmod(0o755)


def run(directory):
    env = {"PATH": f"{directory / 'bin'}:/usr/bin:/bin"}
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(directory / "repo")],
        capture_output=True,
        text=True,
        timeout=30,
        env=env,
        check=False,
    )


class TestLintCiCli:
    def test_merges_job_files_without_the_local_include_and_exits_0_when_valid(self, repo):
        # Arrange
        capture = repo / "captured.yml"
        stub(repo, "glab", f'cp "$3" "{capture}"\necho \'CI/CD YAML is valid\'')
        # Act
        result = run(repo)
        # Assert
        merged = capture.read_text(encoding="utf-8")
        assert result.returncode == 0
        assert result.stdout.startswith("method=glab")
        assert "unit-test:" in merged
        assert "local:" not in merged
        assert not re.search(r"^include:", merged, re.MULTILINE)
        assert not re.search(r"^---$", merged, re.MULTILINE)

    def test_exits_1_and_prints_the_raw_message_when_invalid(self, repo):
        # Arrange
        stub(repo, "glab", "echo 'jobs:unit-test config contains unknown keys: foo'\nexit 1")
        # Act
        result = run(repo)
        # Assert
        assert result.returncode == 1
        assert "unknown keys: foo" in result.stdout

    def test_falls_back_to_syntax_checking_when_glab_is_not_authenticated(self, repo):
        # Arrange
        stub(repo, "glab", "echo '401 Unauthorized' >&2\nexit 1")
        stub(repo, "yamllint", "exit 0")
        # Act
        result = run(repo)
        # Assert
        assert result.returncode == 0
        assert "method=yamllint scope=syntax" in result.stdout

    def test_exits_1_when_there_is_no_root_pipeline_file(self, tmp_path):
        # Arrange
        env = dict(os.environ)
        # Act
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(tmp_path)],
            capture_output=True,
            text=True,
            timeout=30,
            env=env,
            check=False,
        )
        # Assert
        assert result.returncode == 1
        assert "no .gitlab-ci.yml" in result.stderr
