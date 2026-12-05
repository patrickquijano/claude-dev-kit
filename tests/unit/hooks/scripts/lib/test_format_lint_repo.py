import errno
import json

import pytest
from hook_io import Result
from support import load_script
from tools import Step

mod = load_script("hooks/scripts/lib/format_lint_repo.py")


class Repo:
    """In-memory repo: `files` map, git answers from `status`/`diff`/`untracked`, tools on PATH, a state file."""

    def __init__(self, files=None, status=b" M a.yml\0", diff=b"d1", untracked=(), tools=("yamlfmt", "yamllint")):
        self.files = {"/proj/a.yml": "a: 1\n"} if files is None else files
        self.status, self.diff, self.untracked = status, diff, list(untracked)
        self.tools = tools
        self.state = {}
        self.runs = []
        self.git_calls = []
        self.results = {}
        self.clock = 0.0
        self.write_error = None
        self.git_fail = False

    def git(self, _cwd, args):
        self.git_calls.append(args[0])
        if self.git_fail:
            return Result(128)
        if args[0] == "status":
            return Result(0, self.status)
        if args[0] == "diff":
            return Result(0, self.diff)
        listing = "\0".join(self.untracked) + ("\0" if self.untracked else "")
        if "-co" in args:
            listing = "\0".join(p[len("/proj/") :] for p in self.files) + "\0"
        return Result(0, listing.encode())

    def run(self, cmd, argv, _cwd, _timeout=60):
        self.runs.append((cmd, argv))
        outcome = self.results.get(cmd, Result(0))
        return outcome(self) if callable(outcome) else outcome

    def read_bytes(self, path):
        if path == "/state":
            if "state" not in self.state:
                raise FileNotFoundError(path)
            return self.state["state"]
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path].encode()

    def write_bytes(self, path, data):
        if self.write_error:
            raise self.write_error
        if path == "/state":
            self.state["state"] = data
        else:
            self.files[path] = data.decode()

    def deps(self):
        return mod.RepoDeps(
            is_file=lambda p: p in self.files,
            which=lambda cmd, _p: "/bin/" + cmd if cmd in self.tools else None,
            run=self.run,
            win=False,
            env={"CLAUDE_PROJECT_DIR": "/proj"},
            read_bytes=self.read_bytes,
            write_bytes=self.write_bytes,
            rename=lambda a, b: self.files.__setitem__(b, self.files.pop(a)),
            realpath=lambda p: p,
            cwd=lambda: "/elsewhere",
            pid=1,
            git=self.git,
            now=lambda: self.clock,
            state_path=lambda _cwd: "/state",
        )

    def saved(self):
        return json.loads(self.state["state"])


def touch(repo):
    repo.files["/proj/a.yml"] = "a:  1\n"
    repo.diff = b"d2"
    return Result(0)


class TestSplitNul:
    def test_splits_nul_separated_stdout_into_names(self):
        # Arrange / Act
        result = mod.split_nul(Result(0, b"a\0b c\0"))
        # Assert
        assert result == ["a", "b c"]

    @pytest.mark.parametrize("stdout", [b"", b"\0\0"])
    def test_returns_an_empty_list_for_no_names(self, stdout):
        # Arrange / Act
        result = mod.split_nul(Result(0, stdout))
        # Assert
        assert result == []


class TestPathspecs:
    def test_builds_a_case_insensitive_glob_per_extension(self):
        # Arrange / Act
        result = mod.pathspecs(("md", "markdown"), ())
        # Assert
        assert result["files"] == [":(glob,icase)**/*.md", ":(glob,icase)**/*.markdown"]

    def test_matches_dockerfile_and_dockerfile_star(self):
        # Arrange / Act
        result = mod.pathspecs(("dockerfile",), ())
        # Assert
        assert result["files"] == [":(glob)**/Dockerfile", ":(glob)**/Dockerfile.*"]

    def test_adds_each_step_config_once_as_a_literal_path(self):
        # Arrange
        steps = (Step(configs=("c1", "c2")), Step(alt=(Step(configs=("c2", "c3")),)))
        # Act
        result = mod.pathspecs(("x",), steps)
        # Assert
        assert result["all"][1:] == [":(literal)c1", ":(literal)c2", ":(literal)c3"]

    def test_adds_no_literal_paths_when_no_step_has_configs(self):
        # Arrange / Act
        result = mod.pathspecs(("x",), (Step(),))
        # Assert
        assert result["all"] == result["files"]


class TestChunks:
    def test_keeps_files_together_when_they_fit(self):
        # Arrange / Act
        result = mod.chunks(["a", "b", "c"])
        # Assert
        assert result == [["a", "b", "c"]]

    def test_splits_when_the_next_file_would_exceed_the_limit(self):
        # Arrange / Act
        result = mod.chunks(["aaaa", "bbbb", "cccc"], 14)
        # Assert
        assert result == [["aaaa", "bbbb"], ["cccc"]]

    def test_returns_no_chunks_for_no_files(self):
        # Arrange / Act
        result = mod.chunks([])
        # Assert
        assert result == []

    def test_puts_an_oversized_file_in_its_own_chunk(self):
        # Arrange / Act
        result = mod.chunks(["a", "x" * 50, "b"], 10)
        # Assert
        assert result == [["a"], ["x" * 50], ["b"]]


class TestFingerprint:
    def test_is_empty_without_a_diff_or_untracked_files(self):
        # Arrange
        repo = Repo(diff=b"")
        # Act
        result = mod.fingerprint("/proj", ["s"], repo.deps())
        # Assert
        assert result == ""

    def test_hashes_a_diff_into_a_hex_digest(self):
        # Arrange
        repo = Repo(diff=b"changes")
        # Act
        result = mod.fingerprint("/proj", ["s"], repo.deps())
        # Assert
        assert len(result) == 64

    def test_differs_when_an_untracked_file_content_differs(self):
        # Arrange
        one = Repo(files={"/proj/n.yml": "1"}, diff=b"", untracked=["n.yml"])
        two = Repo(files={"/proj/n.yml": "2"}, diff=b"", untracked=["n.yml"])
        # Act
        first, second = mod.fingerprint("/proj", ["s"], one.deps()), mod.fingerprint("/proj", ["s"], two.deps())
        # Assert
        assert first != second

    def test_still_counts_an_untracked_file_that_cannot_be_read(self):
        # Arrange
        repo = Repo(files={}, diff=b"", untracked=["gone.yml"])
        # Act
        result = mod.fingerprint("/proj", ["s"], repo.deps())
        # Assert
        assert len(result) == 64

    def test_lets_an_unexpected_read_error_bubble(self):
        # Arrange
        repo = Repo(diff=b"", untracked=["n.yml"])
        deps = repo.deps()

        def denied(_path):
            raise PermissionError("no")

        deps.read_bytes = denied
        # Act / Assert
        with pytest.raises(PermissionError):
            mod.fingerprint("/proj", ["s"], deps)

    def test_is_none_when_git_fails(self):
        # Arrange
        repo = Repo()
        repo.git_fail = True
        # Act
        result = mod.fingerprint("/proj", ["s"], repo.deps())
        # Assert
        assert result is None

    def test_is_none_when_git_reports_an_error(self):
        # Arrange
        deps = Repo().deps()
        deps.git = lambda *_a: Result(None, error=OSError("no git"))
        # Act
        result = mod.fingerprint("/proj", ["s"], deps)
        # Assert
        assert result is None


class TestGroupFiles:
    def test_keeps_sorted_unique_files_with_a_matching_extension(self):
        # Arrange
        repo = Repo(files={"/proj/b.yml": "", "/proj/a.yaml": "", "/proj/c.txt": ""})
        # Act
        result = mod.group_files("/proj", ("yaml", "yml"), ["s"], repo.deps())
        # Assert
        assert result == ["a.yaml", "b.yml"]

    def test_drops_files_under_node_modules_and_git(self):
        # Arrange
        repo = Repo(files={"/proj/node_modules/x/a.yml": "", "/proj/.git/b.yml": "", "/proj/c.yml": ""})
        # Act
        result = mod.group_files("/proj", ("yml",), ["s"], repo.deps())
        # Assert
        assert result == ["c.yml"]

    def test_drops_file_names_with_cmd_metacharacters_on_windows(self):
        # Arrange
        repo = Repo(files={"/proj/a%b.yml": "", "/proj/c.yml": ""})
        deps = repo.deps()
        deps.win = True
        # Act
        result = mod.group_files("/proj", ("yml",), ["s"], deps)
        # Assert
        assert result == ["c.yml"]

    def test_keeps_the_same_file_names_off_windows(self):
        # Arrange
        repo = Repo(files={"/proj/a%b.yml": ""})
        # Act
        result = mod.group_files("/proj", ("yml",), ["s"], repo.deps())
        # Assert
        assert result == ["a%b.yml"]

    def test_drops_files_that_no_longer_exist_on_disk(self):
        # Arrange
        repo = Repo(files={"/proj/a.yml": ""})
        deps = repo.deps()
        deps.is_file = lambda _p: False
        # Act
        result = mod.group_files("/proj", ("yml",), ["s"], deps)
        # Assert
        assert result == []

    def test_is_empty_when_git_fails(self):
        # Arrange
        repo = Repo()
        repo.git_fail = True
        # Act
        result = mod.group_files("/proj", ("yml",), ["s"], repo.deps())
        # Assert
        assert result == []


class TestRunStep:
    def test_runs_one_batch_and_succeeds(self):
        # Arrange
        repo = Repo()
        failures = []
        # Act
        ok = mod.run_step(Step(cmd="yamllint"), ["a.yml", "b.yml"], "/proj", failures, 100, repo.deps())
        # Assert
        assert (ok, repo.runs, failures) == (True, [("yamllint", ["a.yml", "b.yml"])], [])

    def test_runs_once_per_file_when_the_args_name_the_file(self):
        # Arrange
        repo = Repo()
        step = Step(cmd="xmllint", args=("--format", "{file}"))
        # Act
        mod.run_step(step, ["a.xml", "b.xml"], "/proj", [], 100, repo.deps())
        # Assert
        assert [r[1] for r in repo.runs] == [["--format", "a.xml"], ["--format", "b.xml"]]

    def test_writes_stdout_back_to_the_file_for_stdout_steps(self):
        # Arrange
        repo = Repo(files={"/proj/a.xml": "x"})
        repo.results["xmlstarlet"] = Result(0, b"formatted")
        # Act
        mod.run_step(Step(cmd="xmlstarlet", stdout=True), ["a.xml"], "/proj", [], 100, repo.deps())
        # Assert
        assert repo.files["/proj/a.xml"] == "formatted"

    def test_records_the_command_and_its_output_when_it_fails(self):
        # Arrange
        repo = Repo()
        repo.results["yamllint"] = Result(1, b"bad")
        failures = []
        # Act
        ok = mod.run_step(Step(cmd="yamllint", strict=("--strict",)), ["a.yml"], "/proj", failures, 100, repo.deps())
        # Assert
        assert (ok, failures) == (False, ["$ yamllint --strict a.yml\nbad"])

    def test_does_not_run_once_the_deadline_has_passed(self):
        # Arrange
        repo = Repo()
        failures = []
        # Act
        ok = mod.run_step(Step(cmd="yamllint"), ["a.yml"], "/proj", failures, -1, repo.deps())
        # Assert
        assert (ok, repo.runs) == (False, [])
        assert failures == [f"$ yamllint\nTimed out after {mod.BUDGET}s total; not run on 1 files."]

    def test_wraps_npx_steps_and_caps_the_timeout(self):
        # Arrange
        repo = Repo()
        seen = []
        deps = repo.deps()
        deps.run = lambda cmd, argv, cwd, timeout=60: seen.append((cmd, argv, timeout)) or Result(0)
        # Act
        mod.run_step(Step(cmd="prettier", npx=True), ["a.md"], "/proj", [], 1000, deps)
        # Assert
        assert seen == [("npx", ["--no-install", "prettier", "a.md"], 300)]


class TestFormatLintRepo:
    def test_reports_each_step_that_changed_the_group_files(self):
        # Arrange
        repo = Repo()
        repo.results["yamlfmt"] = touch
        # Act
        result = mod.format_lint_repo({}, repo.deps())
        # Assert
        assert result == {"systemMessage": "✅ Format yamlfmt: 1 .yaml files"}

    def test_stays_silent_but_records_state_when_passing_steps_change_nothing(self):
        # Arrange
        repo = Repo()
        # Act
        result = mod.format_lint_repo({}, repo.deps())
        # Assert
        assert result is None
        assert repo.saved()["yaml"] == mod.hashlib.sha256(b"d1").hexdigest()

    def test_continues_claude_with_the_failure_output(self):
        # Arrange
        repo = Repo()
        repo.results["yamllint"] = Result(1, b"a.yml: bad")
        # Act
        result = mod.format_lint_repo({}, repo.deps())
        # Assert
        assert result["systemMessage"] == "❌ Lint yamllint: 1 .yaml files"
        assert "$ yamllint --strict a.yml\na.yml: bad" in result["hookSpecificOutput"]["additionalContext"]

    def test_skips_the_group_linter_when_its_formatter_fails(self):
        # Arrange
        repo = Repo()
        repo.results["yamlfmt"] = Result(1, b"x")
        # Act
        mod.format_lint_repo({}, repo.deps())
        # Assert
        assert [r[0] for r in repo.runs] == ["yamlfmt"]

    def test_does_nothing_on_a_clean_tree_with_no_saved_state(self):
        # Arrange
        repo = Repo(status=b"")
        # Act
        result = mod.format_lint_repo({}, repo.deps())
        # Assert
        assert (result, repo.git_calls, repo.runs) == (None, ["status"], [])

    def test_does_nothing_on_a_clean_tree_whose_saved_fingerprints_are_empty(self):
        # Arrange
        repo = Repo(status=b"")
        repo.state["state"] = b'{"yaml":""}'
        # Act
        result = mod.format_lint_repo({}, repo.deps())
        # Assert
        assert (result, repo.git_calls) == (None, ["status"])

    def test_still_runs_the_loop_on_a_clean_tree_with_a_saved_fingerprint(self):
        # Arrange
        repo = Repo(status=b"", diff=b"")
        repo.state["state"] = b'{"yaml":"abc"}'
        # Act
        mod.format_lint_repo({}, repo.deps())
        # Assert
        assert repo.saved()["yaml"] == ""

    def test_skips_groups_whose_fingerprint_matches_the_saved_state(self):
        # Arrange
        repo = Repo()
        digest = mod.hashlib.sha256(b"d1").hexdigest()
        repo.state["state"] = json.dumps({"yaml": digest}).encode()
        # Act
        mod.format_lint_repo({}, repo.deps())
        # Assert
        assert repo.runs == []

    @pytest.mark.parametrize("which", ["status", "diff"])
    def test_does_nothing_when_git_fails(self, which):
        # Arrange
        repo = Repo()
        deps = repo.deps()
        original = deps.git
        deps.git = lambda cwd, args: Result(128) if args[0] == which else original(cwd, args)
        # Act
        result = mod.format_lint_repo({}, deps)
        # Assert
        assert (result, repo.runs) == (None, [])

    def test_treats_a_corrupt_state_file_as_empty(self):
        # Arrange
        repo = Repo()
        repo.state["state"] = b"not json"
        # Act
        mod.format_lint_repo({}, repo.deps())
        # Assert
        assert "yaml" in repo.saved()

    def test_lets_an_unexpected_state_read_error_bubble(self):
        # Arrange
        deps = Repo().deps()

        def denied(_path):
            raise PermissionError("no")

        deps.read_bytes = denied
        # Act / Assert
        with pytest.raises(PermissionError):
            mod.format_lint_repo({}, deps)

    def test_skips_an_unwritable_state_file(self):
        # Arrange
        repo = Repo()
        repo.write_error = OSError(errno.EROFS, "read-only")
        # Act
        result = mod.format_lint_repo({}, repo.deps())
        # Assert
        assert result is None

    def test_lets_an_unexpected_state_write_error_bubble(self):
        # Arrange
        repo = Repo()
        repo.write_error = OSError(errno.EIO, "io")
        # Act / Assert
        with pytest.raises(OSError, match="io"):
            mod.format_lint_repo({}, repo.deps())

    def test_lets_a_project_directory_error_bubble(self):
        # Arrange
        deps = Repo().deps()

        def missing(_path):
            raise FileNotFoundError("gone")

        deps.realpath = missing
        # Act / Assert
        with pytest.raises(FileNotFoundError):
            mod.format_lint_repo({}, deps)
