import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[5]
SCRIPT = ROOT / "skills/build-gitlab-ci/scripts/resolve_image_tag.py"


def stubs(tmp_path, tools):
    for name, body in tools.items():
        path = tmp_path / name
        path.write_text(body, encoding="utf-8")
        path.chmod(0o755)
    return tmp_path


def run(directory, *args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        timeout=30,
        env={"PATH": f"{directory}:/usr/bin:/bin"},
        check=False,
    )


def crane(tags):
    quoted = " ".join(f"'{tag}'" for tag in tags)
    return f"#!/bin/sh\nprintf '%s\\n' {quoted}\n"


class TestResolveImageTagCli:
    def test_picks_the_highest_stable_tag(self, tmp_path):
        # Arrange
        directory = stubs(tmp_path, {"crane": crane(["1.2.3", "1.10.0", "1.9.9", "latest"])})
        # Act
        result = run(directory, "example/app")
        # Assert
        assert result.returncode == 0
        assert json.loads(result.stdout) == {
            "image": "example/app",
            "tag": "1.10.0",
            "method": "crane",
            "tried": ["crane"],
        }

    @pytest.mark.parametrize("image", ["bad name; rm -rf /", "UPPER/case", "a/../b"])
    def test_rejects_a_bad_image_name(self, tmp_path, image):
        # Arrange
        directory = stubs(tmp_path, {"crane": crane(["1.0.0"])})
        # Act
        result = run(directory, image)
        # Assert
        assert (result.returncode, result.stdout) == (1, "")
