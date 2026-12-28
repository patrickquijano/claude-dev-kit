import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
SCRIPT = ROOT / "skills" / "update-editorconfig" / "scripts" / "stale_sections.py"
GIT_ENV = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
C_LOCALE = {"LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}


class TestStaleSectionsCli:
    def test_decodes_git_names_as_utf8_under_the_c_locale(self, tmp_path):
        # Arrange
        env = {**os.environ, **GIT_ENV, **C_LOCALE}
        subprocess.run(["git", "init", "-q", str(tmp_path)], env=env, check=True, timeout=30)
        (tmp_path / "caf\u00e9.md").write_text("", encoding="utf-8")
        # `?` matches one character, so a name decoded byte by byte turns `[caf?.md]` stale.
        (tmp_path / ".editorconfig").write_text("[*.md]\n[caf?.md]\n[*.py]\n", encoding="utf-8")
        # Act
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--root", str(tmp_path)],
            env=env,
            capture_output=True,
            encoding="utf-8",
            timeout=60,
            check=False,
        )
        # Assert
        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout)["stale"] == ["*.py"]
