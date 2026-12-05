import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[5] / "skills" / "setup-spec-kit" / "scripts" / "plan_extensions.py"


@pytest.fixture
def project(tmp_path):
    """A project dir plus a fake `specify` on PATH that prints a fixed extension list."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "specify"
    fake.write_text(
        f'#!{sys.executable}\nprint(\'[{{"id": "assess", "priority": 20}}]\')\n',
        encoding="utf-8",
    )
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    work = tmp_path / "work"
    work.mkdir()
    return work, bin_dir


def run(cwd, bin_dir, *args):
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], cwd=cwd, capture_output=True, text=True, timeout=30, env=env, check=False
    )


@pytest.mark.skipif(sys.platform == "win32", reason="the fake specify is a shebang script")
class TestPlanExtensionsCli:
    def test_prints_the_plan_from_the_specify_cli_and_the_gitignore(self, project):
        # Arrange
        work, bin_dir = project
        (work / ".gitignore").write_text(".specify/extensions/.cache/\n", encoding="utf-8")
        (work / ".claude" / "skills" / "speckit-bug-fix").mkdir(parents=True)
        # Act
        res = run(work, bin_dir)
        # Assert
        out = json.loads(res.stdout)
        assert (
            res.returncode,
            [a["id"] for a in out["extensions"]["adds"]],
            out["extensions"]["ok"],
            "speckit-bug-fix" in out["skills"]["missing"]["bug"],
            len(out["gitignore"]["missing"]),
        ) == (0, ["agent-context", "bug"], ["assess"], False, 3)

    def test_exits_1_with_ok_false_when_specify_is_not_installed(self, tmp_path):
        # Arrange
        work = tmp_path / "work"
        work.mkdir()
        empty = tmp_path / "empty"
        empty.mkdir()
        env = {**os.environ, "PATH": str(empty)}
        # Act
        res = subprocess.run(
            [sys.executable, str(SCRIPT)], cwd=work, capture_output=True, text=True, timeout=30, env=env, check=False
        )
        # Assert
        assert (res.returncode, json.loads(res.stdout)["ok"]) == (1, False)

    def test_exits_2_with_usage_on_an_unknown_flag(self, project):
        # Arrange
        work, bin_dir = project
        # Act
        res = run(work, bin_dir, "--bogus", "1")
        # Assert
        assert (res.returncode, res.stderr.startswith("usage:")) == (2, True)

    def test_exits_1_for_a_gitignore_outside_the_project(self, project):
        # Arrange
        work, bin_dir = project
        # Act
        res = run(work, bin_dir, "--gitignore", "../x")
        # Assert
        assert (res.returncode, json.loads(res.stdout)["ok"]) == (1, False)
