import sys

import pytest
from support import load_script

mod = load_script("hooks/scripts/lib/hook_io.py")


class TestSpawn:
    def test_captures_status_and_raw_output(self, tmp_path):
        # Arrange
        code = "import sys; sys.stdout.buffer.write(b'a\\r\\nb'); sys.stderr.write('e'); sys.exit(3)"
        # Act
        result = mod.spawn(sys.executable, ["-c", code], str(tmp_path), 30)
        # Assert
        assert (result.status, result.stdout, result.stderr, result.error) == (3, b"a\r\nb", b"e", None)

    def test_runs_in_the_given_directory_with_the_given_environment(self, tmp_path):
        # Arrange
        code = "import os; print(os.getcwd(), os.environ['CDK_X'])"
        env = {"CDK_X": "1", "PATH": ""}
        # Act
        result = mod.spawn(sys.executable, ["-c", code], str(tmp_path), 30, env)
        # Assert
        assert result.out.split()[-1] == "1"
        assert result.out.startswith(str(tmp_path.resolve()))

    def test_reports_a_missing_command_as_an_error(self, tmp_path):
        # Arrange / Act
        result = mod.spawn("cdk-no-such-command", [], str(tmp_path), 5)
        # Assert
        assert result.status is None
        assert isinstance(result.error, FileNotFoundError)

    def test_reports_a_timeout_as_an_error(self, tmp_path):
        # Arrange / Act
        result = mod.spawn(sys.executable, ["-c", "import time; time.sleep(30)"], str(tmp_path), 0.5)
        # Assert
        assert (result.status, type(result.error).__name__) == (None, "TimeoutError")


class TestProjectDir:
    def test_resolves_an_existing_directory_to_its_real_path(self, tmp_path):
        # Arrange
        link = tmp_path / "link"
        link.symlink_to(tmp_path, target_is_directory=True)
        # Act
        result = mod.project_dir({"cwd": str(link)}, env={})
        # Assert
        assert result == str(tmp_path.resolve())

    def test_raises_for_a_directory_that_does_not_exist(self, tmp_path):
        # Arrange / Act / Assert
        with pytest.raises(FileNotFoundError):
            mod.project_dir({"cwd": str(tmp_path / "missing")}, env={})
