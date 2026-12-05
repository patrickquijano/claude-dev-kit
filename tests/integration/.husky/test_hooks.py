import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
COMMIT_MSG = ROOT / ".husky" / "commit_msg.py"
POST_COMMIT = ROOT / ".husky" / "post_commit.py"


@pytest.fixture
def repo(tmp_path):
    env = {
        **os.environ,
        "HOME": str(tmp_path),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.com",
    }
    work = tmp_path / "work"
    work.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=work, env=env, check=True)
    subprocess.run(["git", "config", "commit.gpgsign", "false"], cwd=work, env=env, check=True)
    return work, env


def run(script, args, cwd, env):
    return subprocess.run(
        [sys.executable, str(script), *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=60, check=False
    )


class TestCommitMsgCli:
    def test_passes_silently_when_both_checks_are_skipped(self, repo):
        # Arrange
        work, env = repo
        (work / "msg").write_text("feat: add x\n", encoding="utf-8")
        # Act
        result = run(COMMIT_MSG, ["--skip-message", "--skip-signing", "msg"], work, env)
        # Assert
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")

    def test_rejects_the_commit_when_signing_is_not_configured(self, repo):
        # Arrange
        work, env = repo
        (work / "msg").write_text("feat: add x\n", encoding="utf-8")
        # Act
        result = run(COMMIT_MSG, ["--skip-message", "msg"], work, env)
        # Assert
        assert result.returncode == 1
        assert result.stdout == '❌ Signed: "feat: add x"\n   commit.gpgsign is not true\n'

    def test_rejects_a_missing_message_file_with_one_stderr_line(self, repo):
        # Arrange
        work, env = repo
        # Act
        result = run(COMMIT_MSG, ["--skip-message", "--skip-signing", "nope"], work, env)
        # Assert
        assert (result.returncode, result.stdout) == (1, "")
        assert result.stderr.startswith("cdk commit-msg: ")
        assert len(result.stderr.splitlines()) == 1

    def test_prints_usage_and_exits_1_for_bad_arguments(self, repo):
        # Arrange
        work, env = repo
        # Act
        result = run(COMMIT_MSG, ["--bogus"], work, env)
        # Assert
        assert result.returncode == 1
        assert result.stderr.startswith("usage: python3 .husky/commit_msg.py ")


class TestPostCommitCli:
    def test_reports_an_unsigned_commit_and_still_exits_0(self, repo):
        # Arrange
        work, env = repo
        subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "fix: y"], cwd=work, env=env, check=True)
        # Act
        result = run(POST_COMMIT, [], work, env)
        # Assert
        assert result.returncode == 0
        assert result.stdout.startswith('❌ Signed: "fix: y"\n   ')

    def test_exits_0_outside_a_repository(self, tmp_path, repo):
        # Arrange
        _work, env = repo
        # Act
        result = run(POST_COMMIT, [], tmp_path, env)
        # Assert
        assert result.returncode == 0
        assert result.stdout.startswith('❌ Signed: ""')
