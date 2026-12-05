import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[5] / "skills/address-github-pull-request-review/scripts/parse_pr_ref.py"


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=15, check=False)


class TestParsePrRefCli:
    @pytest.mark.parametrize(
        ("args", "expected"),
        [
            (["https://github.com/acme/widgets/pull/42"], {"owner": "acme", "repo": "widgets", "number": 42}),
            (["acme/widgets#7"], {"owner": "acme", "repo": "widgets", "number": 7}),
            (
                ["12", "--remote", "git@github.com:acme/widgets.git"],
                {"owner": "acme", "repo": "widgets", "number": 12},
            ),
            (["3", "--remote", "https://github.com/acme/widgets"], {"owner": "acme", "repo": "widgets", "number": 3}),
        ],
    )
    def test_parses_a_reference(self, args, expected):
        # Arrange / Act
        res = run(*args)
        # Assert
        assert (res.returncode, json.loads(res.stdout)) == (0, expected)

    @pytest.mark.parametrize(
        "args",
        [
            ["https://gitlab.com/acme/widgets/pull/1"],
            ["https://github.com/acme/widgets/pull/abc"],
            ["acme/widgets#0"],
            ["5"],
            ["https://github.com/acme/widgets/pull/1/files"],
            ["5", "--remote", "git@gitlab.com:acme/widgets.git"],
            ["foo/bar/pull/x"],
        ],
        ids=[
            "a non-github host",
            "a non-numeric number",
            "number zero",
            "a bare number without a remote",
            "an extra path segment",
            "a non-github remote",
            "a malformed ref",
        ],
    )
    def test_rejects_a_bad_reference(self, args):
        # Arrange / Act
        res = run(*args)
        # Assert
        assert (res.returncode, isinstance(json.loads(res.stdout)["error"], str)) == (1, True)

    def test_exits_2_with_a_usage_line_when_no_reference_is_given(self):
        # Arrange / Act
        res = run()
        # Assert
        assert (res.returncode, "usage:" in res.stderr) == (2, True)
