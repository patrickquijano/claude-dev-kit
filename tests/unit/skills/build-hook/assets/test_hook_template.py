import io
import json

import pytest
from support import load_script

mod = load_script("skills/build-hook/assets/hook_template.py")


def step(name):
    return {"name": name, "cmd": "tool", "args": [name], "timeout": 1}


def stub_spawn(statuses, error=""):
    calls = []

    def spawn(command, timeout):
        calls.append({"command": list(command), "timeout": timeout})
        index = len(calls) - 1
        status = statuses[index] if index < len(statuses) else 0
        return mod.Outcome(status, "", "boom", error)

    return spawn, calls


def make_deps(text, **extra):
    out, err = [], []
    deps = mod.Deps(read_stdin=lambda: text, stdout=out.append, stderr=err.append, **extra)
    return out, err, deps


class TestParseInput:
    def test_returns_the_parsed_object(self):
        # Arrange / Act
        result = mod.parse_input('{"a":1}')
        # Assert
        assert result == {"a": 1}

    def test_accepts_an_empty_object(self):
        # Arrange / Act
        result = mod.parse_input("{}")
        # Assert
        assert result == {}

    def test_raises_on_invalid_json(self):
        # Arrange / Act / Assert
        with pytest.raises(json.JSONDecodeError):
            mod.parse_input("garbage")

    @pytest.mark.parametrize("text", ["[]", "null", "3", '"s"'])
    def test_raises_on_a_value_that_is_not_an_object(self, text):
        # Arrange / Act / Assert
        with pytest.raises(TypeError, match="not a JSON object"):
            mod.parse_input(text)


class TestRequireField:
    def test_returns_a_top_level_field_of_the_right_type(self):
        # Arrange / Act
        value = mod.require_field({"hook_event_name": "Stop"}, "hook_event_name", str)
        # Assert
        assert value == "Stop"

    def test_returns_a_nested_field_by_dotted_path(self):
        # Arrange / Act
        value = mod.require_field({"tool_input": {"command": "ls"}}, "tool_input.command", str)
        # Assert
        assert value == "ls"

    def test_returns_an_object_field(self):
        # Arrange / Act
        value = mod.require_field({"tool_input": {"a": 1}}, "tool_input", dict)
        # Assert
        assert value == {"a": 1}

    def test_raises_naming_the_path_when_the_field_is_missing(self):
        # Arrange / Act / Assert
        with pytest.raises(TypeError, match=r"tool_input\.command"):
            mod.require_field({}, "tool_input.command", str)

    @pytest.mark.parametrize(
        ("data", "path", "expected"),
        [({"n": 1}, "n", str), ({"o": None}, "o", dict), ({"b": True}, "b", int), ({"s": "x"}, "s.t", str)],
    )
    def test_raises_on_a_wrong_type_on_null_for_object_and_on_a_non_object_parent(self, data, path, expected):
        # Arrange / Act / Assert
        with pytest.raises(TypeError):
            mod.require_field(data, path, expected)


class TestRunSteps:
    def test_runs_every_step_in_order_and_reports_ok(self):
        # Arrange
        spawn, calls = stub_spawn([0, 0])
        # Act
        result = mod.run_steps([step("a"), step("b")], spawn)
        # Assert
        assert result["ok"] is True
        assert [c["command"][1] for c in calls] == ["a", "b"]

    def test_passes_the_command_as_a_list_with_the_step_timeout(self):
        # Arrange
        spawn, calls = stub_spawn([0])
        # Act
        mod.run_steps([step("a")], spawn)
        # Assert
        assert calls[0] == {"command": ["tool", "a"], "timeout": 1}

    def test_stops_at_the_first_failure_and_names_it(self):
        # Arrange
        spawn, calls = stub_spawn([0, 1, 0])
        # Act
        result = mod.run_steps([step("a"), step("b"), step("c")], spawn)
        # Assert
        assert result["ok"] is False
        assert result["failed"] == "b"
        assert len(calls) == 2

    def test_treats_a_spawn_error_as_a_failure(self):
        # Arrange
        def spawn(_command, _timeout):
            return mod.Outcome(None, error="ETIMEDOUT")

        # Act
        result = mod.run_steps([step("a")], spawn)
        # Assert
        assert result["ok"] is False
        assert "ETIMEDOUT" in result["results"][0]["detail"]

    def test_runs_nothing_and_reports_ok_for_no_steps(self):
        # Arrange
        spawn, calls = stub_spawn([])
        # Act
        result = mod.run_steps([], spawn)
        # Assert
        assert [result["ok"], result["failed"], result["results"], calls] == [True, None, [], []]

    def test_truncates_the_detail_to_300_chars(self):
        # Arrange
        def spawn(_command, _timeout):
            return mod.Outcome(1, "", "x" * 500)

        # Act
        result = mod.run_steps([step("a")], spawn)
        # Assert
        assert len(result["results"][0]["detail"]) == 300


class TestMain:
    def test_prints_one_json_line_and_returns_0_when_all_steps_pass(self):
        # Arrange
        out, _err, deps = make_deps('{"hook_event_name":"Stop"}', spawn=stub_spawn([0])[0], steps=[step("a")])
        # Act
        code = mod.main(deps)
        # Assert
        assert code == 0
        assert json.loads(out[0]) == {"systemMessage": "Stop: 1 step ok"}
        assert out[0].endswith("\n")

    def test_pluralizes_the_step_count_for_several_steps(self):
        # Arrange
        out, _err, deps = make_deps(
            '{"hook_event_name":"Stop"}', spawn=stub_spawn([0, 0])[0], steps=[step("a"), step("b")]
        )
        # Act
        code = mod.main(deps)
        # Assert
        assert code == 0
        assert json.loads(out[0]) == {"systemMessage": "Stop: 2 steps ok"}

    def test_warns_with_exit_0_when_a_step_fails_and_block_is_off(self):
        # Arrange
        out, _err, deps = make_deps(
            '{"hook_event_name":"Stop"}', spawn=stub_spawn([1])[0], steps=[step("a")], block=False
        )
        # Act
        code = mod.main(deps)
        # Assert
        assert code == 0
        assert "step a failed" in json.loads(out[0])["systemMessage"]

    def test_returns_2_with_a_stderr_reason_when_a_step_fails_and_block_is_on(self):
        # Arrange
        out, err, deps = make_deps(
            '{"hook_event_name":"PreToolUse"}', spawn=stub_spawn([1])[0], steps=[step("a")], block=True
        )
        # Act
        code = mod.main(deps)
        # Assert
        assert code == 2
        assert "step a failed: boom" in err[0]
        assert out == []

    def test_raises_on_invalid_input(self):
        # Arrange
        _out, _err, deps = make_deps("garbage")
        # Act / Assert
        with pytest.raises(json.JSONDecodeError):
            mod.main(deps)

    def test_raises_on_incomplete_input(self):
        # Arrange
        _out, _err, deps = make_deps("{}")
        # Act / Assert
        with pytest.raises(TypeError, match="hook_event_name"):
            mod.main(deps)


class TestReadAll:
    def test_returns_the_text_of_the_stream(self):
        # Arrange
        stream = io.BytesIO(b'{"a":1}')
        # Act
        text = mod.read_all(stream)
        # Assert
        assert text == '{"a":1}'

    def test_decodes_utf8(self):
        # Arrange
        stream = io.BytesIO("é".encode())
        # Act
        text = mod.read_all(stream)
        # Assert
        assert text == "é"

    def test_returns_an_empty_string_for_an_empty_stream(self):
        # Arrange
        stream = io.BytesIO(b"")
        # Act
        text = mod.read_all(stream)
        # Assert
        assert text == ""

    def test_raises_when_the_input_passes_the_cap(self):
        # Arrange
        stream = io.BytesIO(b"abcdefgh")
        # Act / Assert
        with pytest.raises(ValueError, match="hook input exceeds 6 bytes"):
            mod.read_all(stream, 6)

    def test_accepts_input_exactly_at_the_cap(self):
        # Arrange
        stream = io.BytesIO(b"abcdef")
        # Act
        text = mod.read_all(stream, 6)
        # Assert
        assert text == "abcdef"
