import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[5]


def run(skill, args):
    script = ROOT / "skills" / skill / "scripts" / "pm_detect.py"
    return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True, timeout=60, check=False)


@pytest.mark.parametrize("skill", ["setup-formatters", "setup-linters"])
class TestPmDetectCli:
    def test_detects_the_manager_from_a_lockfile(self, skill, tmp_path):
        # Arrange
        (tmp_path / "package.json").write_text("{}", encoding="utf-8")
        (tmp_path / "pnpm-lock.yaml").write_text("", encoding="utf-8")
        # Act
        result = run(skill, ["--root", str(tmp_path)])
        # Assert
        out = json.loads(result.stdout)
        assert (result.returncode, out["manager"], out["source"], out["pkg"]) == (0, "pnpm", "lockfile", ".")

    def test_finds_the_nearest_package_below_the_root(self, skill, tmp_path):
        # Arrange
        (tmp_path / "app" / "src").mkdir(parents=True)
        (tmp_path / "app" / "package.json").write_text("{}", encoding="utf-8")
        # Act
        result = run(skill, ["--root", str(tmp_path), "--cwd", str(tmp_path / "app" / "src")])
        # Assert
        assert json.loads(result.stdout)["pkg"] == "app"

    def test_accepts_a_cwd_reached_through_a_symlink(self, skill, tmp_path):
        # Arrange
        repo = tmp_path / "repo"
        (repo / "app").mkdir(parents=True)
        (repo / "app" / "package.json").write_text("{}", encoding="utf-8")
        link = tmp_path / "link"
        link.symlink_to(repo, target_is_directory=True)
        # Act
        result = run(skill, ["--root", str(repo), "--cwd", str(link / "app")])
        # Assert
        assert (result.returncode, json.loads(result.stdout)["pkg"]) == (0, "app")

    def test_exits_2_when_a_symlink_below_root_leads_outside_it(self, skill, tmp_path):
        # Arrange
        repo = tmp_path / "repo"
        repo.mkdir()
        (tmp_path / "outside").mkdir()
        (repo / "link").symlink_to(tmp_path / "outside", target_is_directory=True)
        # Act
        result = run(skill, ["--root", str(repo), "--cwd", str(repo / "link")])
        # Assert
        assert (result.returncode, result.stdout) == (2, "")

    def test_exits_2_with_a_usage_line_for_a_relative_root(self, skill):
        # Arrange / Act
        result = run(skill, ["--root", "rel"])
        # Assert
        assert (result.returncode, result.stdout) == (2, "")
        assert result.stderr.startswith("usage: pm_detect.py ")

    def test_exits_2_when_cwd_is_outside_root(self, skill, tmp_path):
        # Arrange / Act
        result = run(skill, ["--root", str(tmp_path), "--cwd", str(tmp_path.parent)])
        # Assert
        assert result.returncode == 2
