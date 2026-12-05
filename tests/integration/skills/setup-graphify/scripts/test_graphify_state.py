import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
SCRIPT = ROOT / "skills" / "setup-graphify" / "scripts" / "graphify_state.py"


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=30, check=False)


class TestGraphifyStateCli:
    def test_state_reads_a_real_directory(self, tmp_path):
        # Arrange
        (tmp_path / ".gitignore").write_text("graphify-out/*\n", encoding="utf-8")
        # Act
        result = run("state", "--root", str(tmp_path))
        # Assert
        out = json.loads(result.stdout)
        assert (result.returncode, out["gitignore"]["missing"]) == (
            0,
            ["!graphify-out/graph.json", "!graphify-out/GRAPH_REPORT.md"],
        )

    def test_append_writes_the_missing_lines_to_disk(self, tmp_path):
        # Arrange
        (tmp_path / ".prettierignore").write_text("dist\n", encoding="utf-8")
        # Act
        result = run("append", "--root", str(tmp_path), "--create-gitignore")
        # Assert
        assert (
            result.returncode,
            (tmp_path / ".prettierignore").read_text(encoding="utf-8"),
            (tmp_path / ".gitignore").exists(),
        ) == (0, "dist\ngraphify-out/\n", True)

    def test_exits_2_with_usage_on_a_missing_root(self):
        # Arrange / Act
        result = run("state")
        # Assert
        assert (result.returncode, result.stderr.startswith("usage:")) == (2, True)

    def test_exits_1_on_a_relative_root(self):
        # Arrange / Act
        result = run("state", "--root", "repo")
        # Assert
        assert (result.returncode, json.loads(result.stdout)["ok"]) == (1, False)

    def test_exits_1_with_one_stderr_line_when_the_root_does_not_exist(self, tmp_path):
        # Arrange / Act
        result = run("state", "--root", str(tmp_path / "nope"))
        # Assert
        assert (result.returncode, result.stderr.startswith("graphify-state: "), len(result.stderr.splitlines())) == (
            1,
            True,
            1,
        )
