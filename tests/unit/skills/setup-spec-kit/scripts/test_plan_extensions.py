import json
import os

import pytest
from support import load_script

mod = load_script("skills/setup-spec-kit/scripts/plan_extensions.py")

CWD = os.path.abspath("/stub-project")
WANTED = mod.parse_wanted(mod.DEFAULT_WANTED)
IGNORE_LINES = mod.IGNORE_LINES


class Io:
    def __init__(self, listing="[]", files=None, run_error=None):
        self.files = files or {}
        self.listing = listing
        self.run_error = run_error
        self.logs = []
        self.errors = []
        self.calls = []

    def run(self, cmd, args):
        self.calls.append([cmd, *args])
        if self.run_error:
            raise self.run_error
        return self.listing

    def deps(self):
        return mod.Deps(
            exists=self.files.__contains__,
            read_file=self.files.__getitem__,
            run=self.run,
            cwd=lambda: CWD,
            log=self.logs.append,
            error=self.errors.append,
        )


class TestParseWanted:
    def test_parses_the_default_table_in_order(self):
        # Arrange / Act
        result = mod.parse_wanted(mod.DEFAULT_WANTED)
        # Assert
        assert result == [
            {"id": "agent-context", "priority": 10},
            {"id": "assess", "priority": 20},
            {"id": "bug", "priority": 30},
        ]

    def test_tolerates_spaces_and_a_trailing_comma(self):
        # Arrange / Act
        result = mod.parse_wanted(" a=1 , b=2 ,")
        # Assert
        assert result == [{"id": "a", "priority": 1}, {"id": "b", "priority": 2}]

    @pytest.mark.parametrize("text", ["a=x", "A=1", "=1", "a", "a=1=2"])
    def test_rejects_a_malformed_entry(self, text):
        # Arrange / Act / Assert
        with pytest.raises(mod.PlanError, match="invalid --wanted entry"):
            mod.parse_wanted(text)

    def test_rejects_an_empty_list(self):
        # Arrange / Act / Assert
        with pytest.raises(mod.PlanError, match="lists no extensions"):
            mod.parse_wanted("")

    def test_rejects_a_repeated_id(self):
        # Arrange / Act / Assert
        with pytest.raises(mod.PlanError, match="repeats an id"):
            mod.parse_wanted("a=1,a=2")


class TestPlanExtensions:
    def test_adds_an_absent_extension_and_fixes_a_wrong_priority(self):
        # Arrange
        listing = [{"id": "agent-context", "priority": 10}, {"id": "assess", "priority": 99}]
        # Act
        result = mod.plan_extensions(listing, WANTED)
        # Assert
        assert result == {
            "adds": [{"id": "bug", "priority": 30}],
            "priorityFixes": [{"id": "assess", "from": 99, "to": 20}],
            "ok": ["agent-context"],
        }

    def test_accepts_an_object_with_an_extensions_array_and_reports_all_ok(self):
        # Arrange
        listing = {"extensions": [dict(w) for w in WANTED]}
        # Act
        result = mod.plan_extensions(listing, WANTED)
        # Assert
        assert result == {"adds": [], "priorityFixes": [], "ok": ["agent-context", "assess", "bug"]}

    @pytest.mark.parametrize("listing", [{"foo": 1}, "x", None, 3])
    def test_raises_when_the_json_has_no_extensions_array(self, listing):
        # Arrange / Act / Assert
        with pytest.raises(mod.PlanError, match="extension list JSON"):
            mod.plan_extensions(listing, WANTED)

    def test_ignores_entries_without_a_string_id_so_the_extension_is_added(self):
        # Arrange
        listing = [None, {"priority": 10}, "agent-context"]
        # Act
        result = mod.plan_extensions(listing, [{"id": "agent-context", "priority": 10}])
        # Assert
        assert result["adds"] == [{"id": "agent-context", "priority": 10}]

    def test_a_missing_priority_is_a_fix_from_null(self):
        # Arrange
        listing = [{"id": "bug"}]
        # Act
        result = mod.plan_extensions(listing, [{"id": "bug", "priority": 30}])
        # Assert
        assert result["priorityFixes"] == [{"id": "bug", "from": None, "to": 30}]

    def test_a_numeric_string_priority_counts_as_equal(self):
        # Arrange
        listing = [{"id": "bug", "priority": "30"}]
        # Act
        result = mod.plan_extensions(listing, [{"id": "bug", "priority": 30}])
        # Assert
        assert result["ok"] == ["bug"]


class TestMissingIgnoreLines:
    def test_returns_every_line_for_an_absent_file(self):
        # Arrange / Act
        result = mod.missing_ignore_lines(None)
        # Assert
        assert result == IGNORE_LINES

    def test_returns_only_the_lines_not_yet_present_with_crlf_endings(self):
        # Arrange
        content = f"node_modules\r\n{IGNORE_LINES[0]}\r\n{IGNORE_LINES[2]}\r\n"
        # Act
        result = mod.missing_ignore_lines(content)
        # Assert
        assert result == [IGNORE_LINES[1], IGNORE_LINES[3]]

    def test_returns_nothing_when_all_lines_are_present(self):
        # Arrange / Act
        result = mod.missing_ignore_lines("\n".join(IGNORE_LINES))
        # Assert
        assert result == []

    def test_does_not_treat_a_substring_or_comment_as_present(self):
        # Arrange
        content = f"# {IGNORE_LINES[0]}\n{IGNORE_LINES[1]}x\n"
        # Act
        result = mod.missing_ignore_lines(content)
        # Assert
        assert result == IGNORE_LINES


class TestMain:
    def test_prints_the_plan_and_missing_lines_with_exit_0(self):
        # Arrange
        gi = os.path.join(CWD, ".gitignore")
        io = Io(listing=json.dumps([{"id": "agent-context", "priority": 10}]), files={gi: f"{IGNORE_LINES[0]}\n"})
        # Act
        code = mod.main([], io.deps())
        # Assert
        res = json.loads(io.logs[0])
        assert (
            code,
            io.calls,
            [a["id"] for a in res["extensions"]["adds"]],
            res["gitignore"],
        ) == (
            0,
            [["specify", "extension", "list", "--json"]],
            ["assess", "bug"],
            {"file": gi, "exists": True, "missing": IGNORE_LINES[1:]},
        )

    def test_reports_an_absent_gitignore_and_honors_wanted(self):
        # Arrange
        io = Io(listing='{"extensions":[]}')
        # Act
        code = mod.main(["--wanted", "x=5"], io.deps())
        # Assert
        res = json.loads(io.logs[0])
        assert (code, res["extensions"]["adds"], res["gitignore"]["exists"], res["gitignore"]["missing"]) == (
            0,
            [{"id": "x", "priority": 5}],
            False,
            IGNORE_LINES,
        )

    def test_reports_missing_skill_dirs_in_the_plan(self):
        # Arrange
        io = Io()
        # Act
        code = mod.main([], io.deps())
        # Assert
        assert (code, json.loads(io.logs[0])["skills"]["missing"]) == (0, mod.REQUIRED_SKILLS)

    @pytest.mark.parametrize("argv", [["--bogus", "1"], ["--wanted"], ["x"], ["--gitignore"]])
    def test_exits_2_with_usage_on_an_unknown_flag_or_missing_value(self, argv):
        # Arrange
        io = Io()
        # Act
        code = mod.main(argv, io.deps())
        # Assert
        assert (code, io.errors, io.calls) == (2, [mod.USAGE], [])

    def test_rejects_a_gitignore_path_outside_the_project(self):
        # Arrange
        io = Io()
        # Act
        code = mod.main(["--gitignore", "../other/.gitignore"], io.deps())
        # Assert
        assert (code, "outside the project" in json.loads(io.logs[0])["error"]) == (1, True)

    def test_reports_non_json_cli_output_as_ok_false(self):
        # Arrange
        io = Io(listing="not json")
        # Act
        code = mod.main([], io.deps())
        # Assert
        assert (code, json.loads(io.logs[0])["ok"]) == (1, False)

    def test_reports_a_list_of_the_wrong_shape_as_ok_false(self):
        # Arrange
        io = Io(listing='{"foo":1}')
        # Act
        code = mod.main([], io.deps())
        # Assert
        assert (code, json.loads(io.logs[0])["error"].startswith("extension list JSON")) == (1, True)

    def test_rethrows_an_error_that_is_not_a_command_failure(self):
        # Arrange
        io = Io(run_error=RuntimeError("boom"))
        # Act / Assert
        with pytest.raises(RuntimeError, match="boom"):
            mod.main([], io.deps())

    def test_reports_a_missing_or_failing_specify_command_as_ok_false(self):
        # Arrange
        missing = Io(run_error=mod.RunError("spawnSync specify ENOENT"))
        failing = Io(run_error=mod.RunError("Command failed: specify\nusage"))
        # Act
        codes = [mod.main([], missing.deps()), mod.main([], failing.deps())]
        # Assert
        assert (codes, json.loads(missing.logs[0])["error"], json.loads(failing.logs[0])["error"]) == (
            [1, 1],
            "spawnSync specify ENOENT",
            "Command failed: specify",
        )

    def test_reports_a_malformed_wanted_as_ok_false(self):
        # Arrange
        io = Io()
        # Act
        code = mod.main(["--wanted", "bad"], io.deps())
        # Assert
        assert (code, "invalid --wanted" in json.loads(io.logs[0])["error"]) == (1, True)


def ls(*tags):
    return "\n".join(f"abc123\trefs/tags/{t}" for t in tags)


class TestLatestTag:
    def test_picks_the_highest_version_numerically(self):
        # Arrange / Act
        tag = mod.latest_tag(ls("v1.2.2", "v1.10.0", "v1.9.9"))
        # Assert
        assert tag == "v1.10.0"

    def test_ignores_pre_release_and_non_version_tags(self):
        # Arrange / Act
        tag = mod.latest_tag(ls("v2.0.0-rc1", "nightly", "v1.0.0"))
        # Assert
        assert tag == "v1.0.0"

    def test_returns_none_when_no_tag_matches(self):
        # Arrange / Act
        tag = mod.latest_tag(ls("nightly", "v1.0"))
        # Assert
        assert tag is None

    @pytest.mark.parametrize("text", ["", None])
    def test_returns_none_for_empty_or_missing_output(self, text):
        # Arrange / Act
        tag = mod.latest_tag(text)
        # Assert
        assert tag is None


class TestMissingSkills:
    def test_reports_nothing_when_every_dir_exists(self):
        # Arrange / Act
        result = mod.missing_skills(lambda _n: True)
        # Assert
        assert result == {}

    def test_groups_missing_dirs_by_source(self):
        # Arrange / Act
        result = mod.missing_skills(lambda n: n not in ("speckit-bug-fix", "speckit-plan"))
        # Assert
        assert result == {"core": ["speckit-plan"], "bug": ["speckit-bug-fix"]}

    def test_reports_every_dir_when_none_exist(self):
        # Arrange / Act
        result = mod.missing_skills(lambda _n: False)
        # Assert
        assert result == mod.REQUIRED_SKILLS

    def test_honors_a_custom_skills_table(self):
        # Arrange / Act
        result = mod.missing_skills(lambda n: n == "a", {"x": ["a", "b"]})
        # Assert
        assert result == {"x": ["b"]}


class TestMainLatestTag:
    def test_prints_the_highest_tag_from_ls_remote(self):
        # Arrange
        io = Io(listing="x\trefs/tags/v0.3.0\nx\trefs/tags/v0.4.1")
        # Act
        code = mod.main(["--latest-tag"], io.deps())
        # Assert
        assert (code, json.loads(io.logs[0]), io.calls[0][:3]) == (
            0,
            {"ok": True, "tag": "v0.4.1"},
            ["git", "ls-remote", "--tags"],
        )

    def test_reports_ok_false_when_no_tag_exists(self):
        # Arrange
        io = Io(listing="")
        # Act
        code = mod.main(["--latest-tag"], io.deps())
        # Assert
        assert (code, json.loads(io.logs[0])["ok"]) == (1, False)

    def test_reports_a_failing_git_ls_remote_as_ok_false(self):
        # Arrange
        io = Io(run_error=mod.RunError("fatal: unable to access"))
        # Act
        code = mod.main(["--latest-tag"], io.deps())
        # Assert
        assert (code, json.loads(io.logs[0])) == (1, {"ok": False, "error": "fatal: unable to access"})

    def test_rethrows_a_git_ls_remote_error_that_is_not_a_command_failure(self):
        # Arrange
        io = Io(run_error=TypeError("boom"))
        # Act / Assert
        with pytest.raises(TypeError, match="boom"):
            mod.main(["--latest-tag"], io.deps())

    def test_rejects_latest_tag_combined_with_another_flag(self):
        # Arrange
        io = Io()
        # Act
        code = mod.main(["--latest-tag", "--wanted", "a=1"], io.deps())
        # Assert
        assert (code, io.calls) == (2, [])
