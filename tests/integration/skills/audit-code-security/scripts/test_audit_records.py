import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[5] / "skills" / "audit-code-security" / "scripts" / "audit_records.py"

GIT_ENV = {
    **{k: v for k, v in os.environ.items() if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")},
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
}

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="symlinks and git config need a POSIX shell setup")


def git(cwd, *args):
    result = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, timeout=30, env=GIT_ENV, check=True
    )
    return result.stdout


def cli(*args):
    """Run the real CLI; return status, parsed stdout (or None), and stderr."""
    r = subprocess.run(
        [sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=30, env=GIT_ENV, check=False
    )
    return r.returncode, json.loads(r.stdout) if r.stdout else None, r.stderr


def make_repo(base, name="repo"):
    root = (base / name).resolve()
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "t")
    git(root, "config", "commit.gpgsign", "false")
    (root / "src").mkdir()
    (root / "src" / "a.js").write_text("one\n", encoding="utf-8")
    (root / "src" / "b.js").write_text("two\n", encoding="utf-8")
    (root / "README.md").write_text("readme\n", encoding="utf-8")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "init")
    (root / "src" / "a.js").write_text("one\nchanged\n", encoding="utf-8")
    git(root, "commit", "-q", "-am", "change a")
    return root


def scope_of(out):
    return json.loads((Path(out["run"]) / "scope.json").read_text(encoding="utf-8"))


def record(**over):
    return {
        "id": "SA-001",
        "coverage_id": "u1",
        "file": "src/a.js",
        "line": 1,
        "actor": "anonymous user",
        "input": "query string",
        "boundary": "network",
        "impact": "command execution",
        "evidence": "exec(name)",
        "verdict": "confirmed",
        "severity": "high",
        "refutation": "no guard found",
        "fix": "use execFile",
        "regression_test": "request with a;id runs one command",
        "fix_status": "open",
        **over,
    }


@pytest.fixture
def root(tmp_path):
    return make_repo(tmp_path)


class TestInit:
    def test_creates_run_1_then_run_2_under_the_git_ignored_audit_dir(self, root):
        # Arrange
        first = cli("init", "--root", str(root))
        # Act
        second = cli("init", "--root", str(root))
        # Assert
        assert first[0] == 0
        assert first[1]["run"] == str(root / ".cdk-security-audit" / "run-1")
        assert git(root, "status", "--porcelain") == ""
        assert second[1]["run"].endswith("run-2")
        assert (Path(second[1]["run"]) / "scope.json").exists()

    def test_writes_scope_json_with_the_tracked_files(self, root):
        # Arrange
        _status, out, _err = cli("init", "--root", str(root))
        # Act
        scope = scope_of(out)
        # Assert
        assert (scope["files"], scope["root"]) == (["README.md", "src/a.js", "src/b.js"], str(root))

    def test_lists_a_committed_env_file_in_sensitive_and_keeps_it_out_of_files(self, root):
        # Arrange
        (root / ".env").write_text("X=1\n", encoding="utf-8")
        git(root, "add", ".env")
        git(root, "commit", "-q", "-m", "add env")
        # Act
        _status, out, _err = cli("init", "--root", str(root))
        # Assert
        scope = scope_of(out)
        assert (scope["sensitive"], ".env" in scope["files"]) == ([".env"], False)

    def test_hides_a_committed_symlink_to_a_file_outside_the_repo(self, root, tmp_path):
        # Arrange
        outside = tmp_path / "target.txt"
        outside.write_text("data\n", encoding="utf-8")
        (root / "out.txt").symlink_to(outside)
        git(root, "add", "out.txt")
        git(root, "commit", "-q", "-m", "add link")
        # Act
        _status, out, _err = cli("init", "--root", str(root))
        # Assert
        scope = scope_of(out)
        assert (scope["sensitive"], "out.txt" in scope["files"]) == (["out.txt"], False)

    def test_hides_a_committed_symlink_to_an_env_file(self, root):
        # Arrange
        (root / ".env").write_text("X=1\n", encoding="utf-8")
        (root / "config.txt").symlink_to(".env")
        git(root, "add", "config.txt")
        git(root, "commit", "-q", "-m", "add link")
        # Act
        _status, out, _err = cli("init", "--root", str(root))
        # Assert
        scope = scope_of(out)
        assert ("config.txt" in scope["sensitive"], "config.txt" in scope["files"]) == (True, False)

    def test_hides_a_committed_symlink_to_a_missing_target(self, root):
        # Arrange
        (root / "dangling.txt").symlink_to("missing-target.txt")
        git(root, "add", "dangling.txt")
        git(root, "commit", "-q", "-m", "add link")
        # Act
        _status, out, _err = cli("init", "--root", str(root))
        # Assert
        scope = scope_of(out)
        assert (scope["sensitive"], "dangling.txt" in scope["files"]) == (["dangling.txt"], False)

    def test_loads_the_bundled_schema_for_profile_deep(self, root):
        # Arrange / Act
        _status, out, _err = cli("init", "--root", str(root), "--profile", "deep")
        # Assert
        assert out["profile"] == "deep"

    def test_keeps_run_files_out_of_scope_on_a_second_init(self, root):
        # Arrange
        cli("init", "--root", str(root))
        # Act
        _status, out, _err = cli("init", "--root", str(root))
        # Assert
        assert any(f.startswith(".cdk-security-audit/") for f in scope_of(out)["files"]) is False

    def test_puts_files_unchanged_in_the_range_into_out_of_scope(self, root):
        # Arrange / Act
        _status, out, _err = cli("init", "--root", str(root), "--range", "HEAD~1..HEAD")
        # Assert
        assert [out["files"], out["out_of_scope"]] == [1, 2]

    def test_filters_by_path_prefix(self, root):
        # Arrange / Act
        _status, out, _err = cli("init", "--root", str(root), "src")
        # Assert
        assert out["files"] == 2

    def test_refuses_a_run_base_symlinked_outside_the_repo(self, root, tmp_path):
        # Arrange
        elsewhere = tmp_path / "elsewhere"
        elsewhere.mkdir()
        (root / ".cdk-security-audit").symlink_to(elsewhere)
        # Act
        status, _out, err = cli("init", "--root", str(root))
        # Assert
        assert (status, err.startswith("audit-records: unsafe run dir")) == (1, True)

    def test_refuses_a_symlinked_gitignore_and_leaves_its_target_alone(self, root, tmp_path):
        # Arrange
        target = tmp_path / "keep.txt"
        target.write_text("keep\n", encoding="utf-8")
        (root / ".cdk-security-audit").mkdir()
        (root / ".cdk-security-audit" / ".gitignore").symlink_to(target)
        # Act
        status, _out, err = cli("init", "--root", str(root))
        # Assert
        assert (status, "not a regular file" in err, target.read_text(encoding="utf-8")) == (1, True, "keep\n")

    def test_refuses_a_tracked_run_base_gitignore_and_leaves_it_unchanged(self, root):
        # Arrange
        ignore_file = root / ".cdk-security-audit" / ".gitignore"
        ignore_file.parent.mkdir()
        ignore_file.write_text("keep\n", encoding="utf-8")
        git(root, "add", "-f", ".cdk-security-audit/.gitignore")
        # Act
        status, _out, err = cli("init", "--root", str(root))
        # Assert
        assert (status, err, ignore_file.read_text(encoding="utf-8")) == (
            1,
            "audit-records: unsafe run dir: .cdk-security-audit/.gitignore is tracked by git\n",
            "keep\n",
        )

    def test_lists_a_tracked_gitlink_in_out_of_scope(self, root):
        # Arrange
        (root / "vendor" / "lib").mkdir(parents=True)
        git(root, "update-index", "--add", "--cacheinfo", f"160000,{'a' * 40},vendor/lib")
        # Act
        _status, out, _err = cli("init", "--root", str(root))
        # Assert
        scope = scope_of(out)
        assert (scope["out_of_scope"], "vendor/lib" in scope["files"]) == (["vendor/lib"], False)

    def test_diffs_a_range_from_the_merge_base(self, root):
        # Arrange
        git(root, "checkout", "-q", "-b", "feature")
        (root / "src" / "b.js").write_text("two\nchanged\n", encoding="utf-8")
        git(root, "commit", "-q", "-am", "change b")
        git(root, "checkout", "-q", "main")
        (root / "README.md").write_text("readme\nmore\n", encoding="utf-8")
        git(root, "commit", "-q", "-am", "change readme")
        git(root, "checkout", "-q", "feature")
        # Act
        _status, out, _err = cli("init", "--root", str(root), "--range", "main..HEAD")
        # Assert
        assert scope_of(out)["files"] == ["src/b.js"]

    @pytest.mark.parametrize(
        "args",
        [["nope"], [".", "nope"], ["--range", "-x..HEAD"], ["--range", "a...b"], ["--profile", "fast"]],
    )
    def test_exits_2_for_a_usage_error(self, root, args):
        # Arrange / Act
        status, _out, _err = cli("init", "--root", str(root), *args)
        # Assert
        assert status == 2

    def test_refuses_an_unknown_ref_with_one_stderr_line_and_exit_1(self, root):
        # Arrange / Act
        status, _out, err = cli("init", "--root", str(root), "--range", "nope..HEAD")
        # Assert
        assert (status, len(err.strip().split("\n"))) == (1, 1)

    def test_exits_2_on_an_unknown_command(self):
        # Arrange / Act
        status, _out, _err = cli("bogus")
        # Assert
        assert status == 2

    def test_exits_1_when_the_root_is_not_a_git_repository(self, tmp_path):
        # Arrange
        plain = tmp_path / "plain"
        plain.mkdir()
        # Act
        status, out, err = cli("init", "--root", str(plain))
        # Assert
        assert (status, out, err.startswith("audit-records: git rev-parse exited")) == (1, None, True)


class TestLedgerAndFindings:
    @pytest.fixture
    def run(self, root):
        _status, out, _err = cli("init", "--root", str(root))
        units = [
            {
                "coverage_id": "u1",
                "paths": ["README.md", "src/a.js", "src/b.js"],
                "entry_points": [],
                "sinks": [],
                "coverage": "covered",
                "wave": 1,
            }
        ]
        (Path(out["run"]) / "ledger.json").write_text(json.dumps({"units": units}), encoding="utf-8")
        return Path(out["run"])

    @staticmethod
    def write(run, records):
        scope = json.loads((run / "scope.json").read_text(encoding="utf-8"))
        doc = {k: scope[k] for k in ("root", "head", "profile", "range")}
        (run / "findings.json").write_text(json.dumps({**doc, "findings": records}), encoding="utf-8")

    def test_ledger_accepts_a_unit_covering_every_file(self, run):
        # Arrange / Act
        status, out, _err = cli("ledger", "--run", str(run))
        # Assert
        assert (status, out) == (0, {"ok": True, "units": 1})

    def test_findings_accepts_a_valid_record(self, run):
        # Arrange
        self.write(run, [record()])
        # Act
        status, out, _err = cli("findings", "--run", str(run))
        # Assert
        assert (status, out["ok"]) == (0, True)

    def test_findings_exits_1_with_an_errors_json_for_a_bad_record(self, run):
        # Arrange
        self.write(run, [record(severity=None)])
        # Act
        status, out, err = cli("findings", "--run", str(run))
        # Assert
        assert (status, [e["rule"] for e in out["errors"]], err) == (1, ["F3"], "")

    def test_findings_exits_2_without_run(self):
        # Arrange / Act
        status, _out, _err = cli("findings")
        # Assert
        assert status == 2

    def test_findings_refuses_a_run_dir_outside_the_audit_base(self, tmp_path):
        # Arrange
        outside = tmp_path / "outside"
        outside.mkdir()
        # Act
        status, _out, err = cli("findings", "--run", str(outside))
        # Assert
        assert (status, "not a <root>" in err) == (1, True)
