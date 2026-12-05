import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[5] / "skills" / "setup-husky" / "scripts" / "merge_prepare.py"


def run(args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=60, check=False)


class TestMergePrepareCli:
    def test_prints_the_merged_prepare_as_json(self):
        # Arrange
        args = ["--pkg", "web", "--existing", "cd .. && husky install web/.husky && build"]
        # Act
        result = run(args)
        # Assert
        assert result.returncode == 0
        assert json.loads(result.stdout) == {"prepare": "cd .. && husky web/.husky && build", "action": "replaced"}

    def test_reads_scripts_prepare_from_a_package_json_file(self, tmp_path):
        # Arrange
        package = tmp_path / "package.json"
        package.write_text('{"scripts":{"prepare":"tsc"}}', encoding="utf-8")
        # Act
        result = run(["--pkg", ".", "--package-json", str(package)])
        # Assert
        assert json.loads(result.stdout) == {"prepare": "tsc && husky", "action": "merged"}

    def test_reads_an_existing_file_inside_the_temp_directory(self, tmp_path):
        # Arrange
        script = tmp_path / "prepare.txt"
        script.write_text("husky install\n", encoding="utf-8")
        # Act
        result = run(["--pkg", ".", "--existing-file", str(script)])
        # Assert
        assert json.loads(result.stdout) == {"prepare": "husky", "action": "replaced"}

    def test_exits_2_for_an_existing_file_outside_the_temp_directory(self):
        # Arrange
        outside = str(Path(__file__).resolve())
        # Act
        result = run(["--pkg", ".", "--existing-file", outside])
        # Assert
        assert (result.returncode, result.stdout) == (2, "")
        assert "inside the temp directory" in result.stderr

    def test_exits_2_for_an_unknown_argument(self):
        # Arrange / Act
        result = run(["--bogus", "x"])
        # Assert
        assert (result.returncode, result.stderr) == (2, "merge-prepare: unknown argument --bogus\n")

    def test_exits_1_with_one_line_for_an_invalid_package_json(self, tmp_path):
        # Arrange
        package = tmp_path / "package.json"
        package.write_text("{nope", encoding="utf-8")
        # Act
        result = run(["--pkg", ".", "--package-json", str(package)])
        # Assert
        assert (result.returncode, result.stderr) == (1, "merge-prepare: --package-json is not valid JSON\n")
