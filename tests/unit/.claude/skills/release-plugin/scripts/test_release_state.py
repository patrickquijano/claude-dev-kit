import json

import pytest
from support import load_script

mod = load_script(".claude/skills/release-plugin/scripts/release_state.py")
ROOT = "/repo"
STATE_FILE = "/repo/.release/state.json"
LEGACY_FILE = "/repo/.release-state.json"


class Fs:
    def __init__(self, files=None):
        self.files = dict(files or {})
        self.out = []
        self.removed = []
        self.dirs = []

    def deps(self):
        def read_text(path):
            if path not in self.files:
                raise FileNotFoundError(path)
            return self.files[path]

        def rm(path):
            self.removed.append(path)
            self.files.pop(path, None)

        return mod.Deps(
            read_text=read_text,
            write_text=self.files.__setitem__,
            mkdir=self.dirs.append,
            rm=rm,
            stdout=self.out.append,
        )


def done_through(n):
    state = mod.empty_state()
    for step in range(1, n + 1):
        state = mod.mark_step(state, step, "done")
    return state


class TestEmptyState:
    def test_has_17_pending_steps(self):
        # Arrange / Act
        state = mod.empty_state()
        # Assert
        assert (len(state["steps"]), {s["status"] for s in state["steps"].values()}) == (17, {"pending"})

    def test_returns_a_fresh_object_each_time(self):
        # Arrange
        first = mod.empty_state()
        # Act
        first["failures"]["x"] = 1
        # Assert
        assert mod.empty_state()["failures"] == {}


class TestCleanValues:
    def test_keeps_whitelisted_single_line_strings(self):
        # Arrange / Act
        result = mod.clean_values({"version": "1.2.3", "pr": "https://x/1"})
        # Assert
        assert result == {"version": "1.2.3", "pr": "https://x/1"}

    def test_accepts_an_empty_object(self):
        # Arrange / Act
        result = mod.clean_values({})
        # Assert
        assert result == {}

    def test_rejects_a_key_outside_the_whitelist(self):
        # Arrange / Act / Assert
        with pytest.raises(ValueError, match="key not allowed: token"):
            mod.clean_values({"token": "x"})

    @pytest.mark.parametrize("value", ["a\nb", "a\rb", "x" * 201, 5, None])
    def test_rejects_a_multi_line_long_or_non_string_value(self, value):
        # Arrange / Act / Assert
        with pytest.raises(ValueError, match="value not allowed for version"):
            mod.clean_values({"version": value})

    @pytest.mark.parametrize("values", [[], "x", None])
    def test_rejects_values_that_are_not_an_object(self, values):
        # Arrange / Act / Assert
        with pytest.raises(TypeError):
            mod.clean_values(values)


class TestMarkStep:
    def test_sets_the_status_and_merges_outputs(self):
        # Arrange
        state = mod.mark_step(mod.empty_state(), 3, "running", outputs={"branch": "feat/x"})
        # Act
        result = mod.mark_step(state, 3, "done", outputs={"head": "abc"})
        # Assert
        assert result["steps"]["3"] == {"status": "done", "inputs": {}, "outputs": {"branch": "feat/x", "head": "abc"}}

    def test_does_not_change_the_original_state(self):
        # Arrange
        state = mod.empty_state()
        # Act
        mod.mark_step(state, 1, "done")
        # Assert
        assert state["steps"]["1"]["status"] == "pending"

    @pytest.mark.parametrize("n", [0, 18, -1, 1.5, True])
    def test_rejects_a_step_outside_1_to_17(self, n):
        # Arrange / Act / Assert
        with pytest.raises(ValueError, match="step must be 1-17"):
            mod.mark_step(mod.empty_state(), n, "done")

    def test_rejects_an_unknown_status(self):
        # Arrange / Act / Assert
        with pytest.raises(ValueError, match="status must be one of"):
            mod.mark_step(mod.empty_state(), 1, "paused")

    def test_rejects_a_disallowed_output_key(self):
        # Arrange / Act / Assert
        with pytest.raises(ValueError, match="key not allowed"):
            mod.mark_step(mod.empty_state(), 1, "done", outputs={"secret": "x"})


class TestResumePoint:
    def test_is_the_first_step_that_is_not_done(self):
        # Arrange / Act
        result = mod.resume_point(done_through(4))
        # Assert
        assert result == 5

    def test_is_step_1_for_a_fresh_state(self):
        # Arrange / Act
        result = mod.resume_point(mod.empty_state())
        # Assert
        assert result == 1

    def test_is_none_when_every_step_is_done(self):
        # Arrange / Act
        result = mod.resume_point(done_through(17))
        # Assert
        assert result is None

    def test_stops_at_a_failed_step(self):
        # Arrange
        state = mod.mark_step(done_through(9), 10, "failed")
        # Act
        result = mod.resume_point(state)
        # Assert
        assert result == 10


class TestValidateState:
    def test_returns_a_valid_state_unchanged(self):
        # Arrange
        state = mod.empty_state()
        # Act
        result = mod.validate_state(state)
        # Assert
        assert result is state

    @pytest.mark.parametrize("value", [None, [], {"schema": 2}, {"schema": True}, {}])
    def test_rejects_a_wrong_schema(self, value):
        # Arrange / Act / Assert
        with pytest.raises(TypeError, match="schema"):
            mod.validate_state(value)

    def test_rejects_a_missing_step(self):
        # Arrange
        state = mod.empty_state()
        del state["steps"]["9"]
        # Act / Assert
        with pytest.raises(TypeError, match="step 9 is malformed"):
            mod.validate_state(state)

    def test_rejects_an_unknown_step_status(self):
        # Arrange
        state = mod.empty_state()
        state["steps"]["2"]["status"] = "weird"
        # Act / Assert
        with pytest.raises(TypeError, match="step 2 is malformed"):
            mod.validate_state(state)

    def test_rejects_failures_that_are_not_an_object(self):
        # Arrange
        state = {**mod.empty_state(), "failures": []}
        # Act / Assert
        with pytest.raises(TypeError, match="failures"):
            mod.validate_state(state)


class TestMigrateLegacy:
    def test_marks_steps_through_last_step_done_with_the_values(self):
        # Arrange
        legacy = {"version": "1.0.0", "branch": "feat/x", "pr": "7", "mergedSha": "abc", "lastStep": 6}
        # Act
        state = mod.migrate_legacy(legacy)
        # Assert
        assert mod.resume_point(state) == 7
        assert state["steps"]["6"]["outputs"] == {"version": "1.0.0", "branch": "feat/x", "pr": "7", "mergedSha": "abc"}

    def test_keeps_step_1_pending_for_last_step_0(self):
        # Arrange / Act
        state = mod.migrate_legacy({"version": "1.0.0", "lastStep": 0})
        # Assert
        assert (mod.resume_point(state), state["steps"]["1"]["outputs"]) == (1, {"version": "1.0.0"})

    def test_ignores_non_string_values(self):
        # Arrange / Act
        state = mod.migrate_legacy({"pr": 7, "lastStep": 1})
        # Assert
        assert state["steps"]["1"]["outputs"] == {}

    @pytest.mark.parametrize("legacy", [{}, {"lastStep": 18}, {"lastStep": -1}, {"lastStep": "3"}, None])
    def test_rejects_a_bad_last_step(self, legacy):
        # Arrange / Act / Assert
        with pytest.raises(TypeError, match="lastStep"):
            mod.migrate_legacy(legacy)


class TestInside:
    def test_joins_a_file_under_the_root(self):
        # Arrange / Act
        result = mod.inside("/repo", ".release/state.json")
        # Assert
        assert result == "/repo/.release/state.json"

    def test_allows_a_dotted_name_that_starts_with_a_dot(self):
        # Arrange / Act
        result = mod.inside("/repo", ".release-state.json")
        # Assert
        assert result == "/repo/.release-state.json"

    def test_rejects_a_path_that_escapes_the_root(self):
        # Arrange / Act / Assert
        with pytest.raises(ValueError, match="escapes"):
            mod.inside("/repo", "../etc/passwd")

    def test_rejects_a_relative_root(self):
        # Arrange / Act / Assert
        with pytest.raises(TypeError, match="absolute"):
            mod.inside("repo", "x")


class TestLoadState:
    def test_reads_the_state_file(self):
        # Arrange
        fs = Fs({STATE_FILE: json.dumps(done_through(2))})
        # Act
        result = mod.load_state(ROOT, fs.deps())
        # Assert
        assert (result["source"], mod.resume_point(result["state"])) == ("state", 3)

    def test_migrates_a_legacy_file_without_writing(self):
        # Arrange
        fs = Fs({LEGACY_FILE: json.dumps({"lastStep": 4})})
        # Act
        result = mod.load_state(ROOT, fs.deps())
        # Assert
        assert (result["source"], mod.resume_point(result["state"]), STATE_FILE in fs.files) == ("legacy", 5, False)

    def test_reports_none_when_neither_file_exists(self):
        # Arrange / Act
        result = mod.load_state(ROOT, Fs().deps())
        # Assert
        assert result == {"state": None, "source": "none"}

    def test_prefers_the_state_file_over_the_legacy_file(self):
        # Arrange
        fs = Fs({STATE_FILE: json.dumps(mod.empty_state()), LEGACY_FILE: json.dumps({"lastStep": 9})})
        # Act
        result = mod.load_state(ROOT, fs.deps())
        # Assert
        assert result["source"] == "state"

    def test_lets_a_corrupt_state_file_bubble(self):
        # Arrange
        fs = Fs({STATE_FILE: "{oops"})
        # Act / Assert
        with pytest.raises(json.JSONDecodeError):
            mod.load_state(ROOT, fs.deps())

    def test_rejects_a_schema_invalid_state_file(self):
        # Arrange
        fs = Fs({STATE_FILE: '{"schema":1}'})
        # Act / Assert
        with pytest.raises(TypeError):
            mod.load_state(ROOT, fs.deps())


class TestSaveState:
    def test_writes_pretty_json_and_removes_the_legacy_file(self):
        # Arrange
        fs = Fs({LEGACY_FILE: "{}"})
        # Act
        mod.save_state(ROOT, mod.empty_state(), fs.deps())
        # Assert
        assert fs.files[STATE_FILE].endswith("}\n")
        assert '  "schema": 1' in fs.files[STATE_FILE]
        assert (fs.dirs, LEGACY_FILE in fs.files) == (["/repo/.release"], False)

    def test_round_trips_through_load_state(self):
        # Arrange
        fs = Fs()
        mod.save_state(ROOT, done_through(3), fs.deps())
        # Act
        loaded = mod.load_state(ROOT, fs.deps())
        # Assert
        assert mod.resume_point(loaded["state"]) == 4

    def test_refuses_to_write_an_invalid_state(self):
        # Arrange
        fs = Fs()
        # Act / Assert
        with pytest.raises(TypeError):
            mod.save_state(ROOT, {"schema": 1}, fs.deps())
        assert fs.files == {}

    def test_refuses_a_relative_root(self):
        # Arrange
        fs = Fs()
        # Act / Assert
        with pytest.raises(TypeError, match="absolute"):
            mod.save_state("repo", mod.empty_state(), fs.deps())


class TestMain:
    def test_mark_then_resume_round_trips(self):
        # Arrange
        fs = Fs()
        mod.main([ROOT, "mark", "1", "done"], fs.deps())
        mod.main([ROOT, "mark", "2", "done", '{"version":"1.0.0"}'], fs.deps())
        # Act
        code = mod.main([ROOT, "resume"], fs.deps())
        # Assert
        assert (code, json.loads(fs.out[0])) == (0, {"source": "state", "resume": 3})

    def test_mark_replaces_a_corrupt_state_file(self):
        # Arrange
        fs = Fs({STATE_FILE: "{oops"})
        # Act
        code = mod.main([ROOT, "mark", "1", "done"], fs.deps())
        # Assert
        assert (code, json.loads(fs.files[STATE_FILE])["steps"]["1"]["status"]) == (0, "done")

    def test_mark_rejects_a_disallowed_output_key(self):
        # Arrange
        fs = Fs()
        # Act / Assert
        with pytest.raises(ValueError, match="key not allowed: token"):
            mod.main([ROOT, "mark", "1", "done", '{"token":"x"}'], fs.deps())

    @pytest.mark.parametrize("step", ["abc", "0", "18", "1.5"])
    def test_mark_rejects_a_bad_step_number(self, step):
        # Arrange
        fs = Fs()
        # Act / Assert
        with pytest.raises(ValueError, match="step must be 1-17"):
            mod.main([ROOT, "mark", step, "done"], fs.deps())

    def test_show_prints_the_source_and_state(self):
        # Arrange
        fs = Fs({STATE_FILE: json.dumps(mod.empty_state())})
        # Act
        code = mod.main([ROOT, "show"], fs.deps())
        # Assert
        assert (code, json.loads(fs.out[0])["source"]) == (0, "state")

    def test_resume_without_state_prints_null_and_exits_1(self):
        # Arrange
        fs = Fs()
        # Act
        code = mod.main([ROOT, "resume"], fs.deps())
        # Assert
        assert (code, json.loads(fs.out[0])) == (1, {"source": "none", "resume": None})

    def test_clear_removes_the_state_directory_and_the_legacy_file(self):
        # Arrange
        fs = Fs()
        # Act
        code = mod.main([ROOT, "clear"], fs.deps())
        # Assert
        assert (code, fs.removed) == (0, ["/repo/.release", LEGACY_FILE])

    @pytest.mark.parametrize("argv", [[], [ROOT, "mark", "1"], [ROOT, "bogus"], [ROOT], [""]])
    def test_exits_2_for_a_usage_error(self, argv):
        # Arrange
        fs = Fs({STATE_FILE: json.dumps(mod.empty_state())})
        # Act
        code = mod.main(argv, fs.deps())
        # Assert
        assert code == 2
