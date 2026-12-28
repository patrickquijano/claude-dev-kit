import json
import os
import subprocess
import sys

import pytest
from support import ROOT, load_script

mod = load_script("skills/switch-branch/scripts/branch_name.py")
SCRIPT = str(ROOT / "skills" / "switch-branch" / "scripts" / "branch_name.py")
ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=30, check=True, env=ENV)


def run(cwd, *args):
    result = subprocess.run(
        [sys.executable, SCRIPT, *args], cwd=cwd, capture_output=True, text=True, timeout=60, check=False, env=ENV
    )
    return result.returncode, json.loads(result.stdout)


def repo_with_origin(tmp_path, origin):
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "remote", "add", "origin", str(origin))
    return root


class TestRemoteCheckFailures:
    def test_raises_remote_check_error_when_ls_remote_times_out(self, monkeypatch):
        # Arrange
        def time_out(args, timeout):
            raise subprocess.TimeoutExpired(["git", *args], timeout)

        monkeypatch.setattr(mod, "_git", time_out)
        # Act
        with pytest.raises(mod.RemoteCheckError) as caught:
            mod._remote_exists("feat/a")
        # Assert
        assert str(caught.value) == "ls-remote timed out"

    def test_reports_the_exit_code_when_ls_remote_fails_with_empty_stderr(self, monkeypatch):
        # Arrange
        monkeypatch.setattr(mod, "_git", lambda args, timeout: subprocess.CompletedProcess(args, 128, "", ""))
        # Act
        with pytest.raises(mod.RemoteCheckError) as caught:
            mod._remote_exists("feat/a")
        # Assert
        assert str(caught.value) == "ls-remote exited 128"

    @pytest.mark.parametrize(
        ("stderr", "expected"),
        [
            (
                "fatal: unable to access 'https://user:pass@host.test/r.git/': no route",
                "fatal: unable to access 'https://host.test/r.git/': no route",
            ),
            ("fatal: 'ssh://a@b:p@host.test/r' failed", "fatal: 'ssh://host.test/r' failed"),
            (
                "fatal: unable to access 'https://host.test/a@b.git/': no route",
                "fatal: unable to access 'https://host.test/a@b.git/': no route",
            ),
            ("git@host.test: Permission denied (publickey).", "git@host.test: Permission denied (publickey)."),
        ],
        ids=["user-and-password", "at-sign-in-userinfo", "at-sign-in-path", "scp-form"],
    )
    def test_strips_only_url_userinfo_from_the_error_line(self, monkeypatch, stderr, expected):
        # Arrange
        monkeypatch.setattr(mod, "_git", lambda args, timeout: subprocess.CompletedProcess(args, 128, "", stderr))
        # Act
        with pytest.raises(mod.RemoteCheckError) as caught:
            mod._remote_exists("feat/a")
        # Assert
        assert str(caught.value) == expected


class TestUnreachableOrigin:
    def test_reports_remote_check_failed_instead_of_a_free_name(self, tmp_path):
        # Arrange
        root = repo_with_origin(tmp_path, tmp_path / "missing.git")
        # Act
        code, out = run(root, "--name", "feat/a")
        # Assert
        assert (code, out["ok"], out["code"]) == (1, False, "remote-check-failed")

    def test_still_returns_the_name_with_no_remote(self, tmp_path):
        # Arrange
        root = repo_with_origin(tmp_path, tmp_path / "missing.git")
        # Act
        code, out = run(root, "--name", "feat/a", "--no-remote")
        # Assert
        assert (code, out["name"]) == (0, "feat/a")
