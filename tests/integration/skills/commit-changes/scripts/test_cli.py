import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[5]
CLASSIFY = ROOT / "skills" / "commit-changes" / "scripts" / "classify_changes.py"
SIGNING = ROOT / "skills" / "commit-changes" / "scripts" / "check_signing.py"


@pytest.fixture
def repo(tmp_path):
    env = {
        **os.environ,
        "HOME": str(tmp_path),
        "CLAUDE_CODE_REMOTE": "",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.com",
    }
    work = tmp_path / "work"
    work.mkdir()
    for args in (["init", "-q"], ["config", "commit.gpgsign", "false"]):
        subprocess.run(["git", *args], cwd=work, env=env, check=True)
    (work / "a.txt").write_text("hi\n", encoding="utf-8")
    subprocess.run(["git", "add", "a.txt"], cwd=work, env=env, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=work, env=env, check=True)
    return work, env


def run(script, args, cwd, env):
    return subprocess.run(
        [sys.executable, str(script), *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=60, check=False
    )


class TestClassifyChangesCli:
    def test_prints_small_for_one_light_tracked_change(self, repo):
        # Arrange
        work, env = repo
        (work / "a.txt").write_text("hi\nmore\n", encoding="utf-8")
        # Act
        result = run(CLASSIFY, [], work, env)
        # Assert
        assert result.returncode == 0
        assert json.loads(result.stdout) == {"path": "small", "reasons": [], "files": 1, "lines": 1, "secrets": []}

    def test_flags_an_untracked_file_that_holds_a_secret(self, repo):
        # Arrange
        work, env = repo
        (work / "notes.txt").write_text("key = ghp_abc\n", encoding="utf-8")
        # Act
        result = run(CLASSIFY, [], work, env)
        # Assert
        out = json.loads(result.stdout)
        assert (out["path"], out["secrets"]) == ("analyzed", ["notes.txt"])

    def test_scopes_the_scan_to_the_given_paths(self, repo):
        # Arrange
        work, env = repo
        (work / "a.txt").write_text("hi\nmore\n", encoding="utf-8")
        (work / "notes.txt").write_text("key = ghp_abc\n", encoding="utf-8")
        # Act
        result = run(CLASSIFY, ["--paths", "a.txt"], work, env)
        # Assert
        assert json.loads(result.stdout)["path"] == "small"

    def test_flags_a_secret_that_follows_a_bare_carriage_return(self, repo):
        # Arrange
        work, env = repo
        (work / "a.txt").write_bytes(b"hi\nfirst\rtoken = ghp_abc\n")
        # Act
        result = run(CLASSIFY, [], work, env)
        # Assert
        assert json.loads(result.stdout)["secrets"] == ["<tracked diff>"]

    def test_goes_analyzed_outside_a_repository(self, tmp_path, repo):
        # Arrange
        _work, env = repo
        # Act
        result = run(CLASSIFY, [], tmp_path, env)
        # Assert
        out = json.loads(result.stdout)
        assert (result.returncode, out["path"], out["reasons"]) == (0, "analyzed", ["read-failed"])


class TestCheckSigningCli:
    def test_exits_1_without_a_signing_key(self, repo):
        # Arrange
        work, env = repo
        # Act
        result = run(SIGNING, ["--root", str(work)], work, env)
        # Assert
        assert result.returncode == 1
        assert json.loads(result.stdout)["errors"][0]["code"] == "no-signing-key"

    def test_exits_0_for_a_gpg_key_without_husky(self, repo):
        # Arrange
        work, env = repo
        subprocess.run(["git", "config", "user.signingkey", "ABCDEF"], cwd=work, env=env, check=True)
        # Act
        result = run(SIGNING, ["--root", str(work)], work, env)
        # Assert
        assert (result.returncode, json.loads(result.stdout)["ok"]) == (0, True)

    def test_exits_1_when_husky_exists_and_gpgsign_is_off(self, repo):
        # Arrange
        work, env = repo
        subprocess.run(["git", "config", "user.signingkey", "ABCDEF"], cwd=work, env=env, check=True)
        (work / ".husky").mkdir()
        # Act
        result = run(SIGNING, ["--root", str(work)], work, env)
        # Assert
        assert result.returncode == 1
        assert json.loads(result.stdout)["errors"][0]["code"] == "gpgsign-off"
