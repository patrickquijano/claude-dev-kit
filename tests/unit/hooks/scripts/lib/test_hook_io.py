import io
import json

import pytest
from support import load_script

mod = load_script("hooks/scripts/lib/hook_io.py")


class FakeIo:
    def __init__(self):
        self.out = []
        self.err = []

    def io(self):
        return mod.Io(self.out.append, self.err.append)


def boom(message="denied"):
    def raiser():
        raise ValueError(message)

    return raiser


class TestDumps:
    def test_is_compact(self):
        # Arrange / Act
        result = mod.dumps({"a": [1, 2], "b": "x"})
        # Assert
        assert result == '{"a":[1,2],"b":"x"}'

    def test_keeps_non_ascii_characters(self):
        # Arrange / Act
        result = mod.dumps({"m": "✅ é"})
        # Assert
        assert result == '{"m":"✅ é"}'


class TestOneLine:
    def test_keeps_only_the_first_line(self):
        # Arrange / Act
        result = mod.one_line(ValueError("first\nsecond"))
        # Assert
        assert result == "first"

    def test_caps_the_line_at_300_characters(self):
        # Arrange / Act
        result = mod.one_line(ValueError("x" * 500))
        # Assert
        assert len(result) == 300

    def test_names_the_type_when_the_message_is_empty(self):
        # Arrange / Act
        result = mod.one_line(KeyError())
        # Assert
        assert result == "KeyError"

    def test_names_the_type_when_the_message_is_only_a_newline(self):
        # Arrange / Act
        result = mod.one_line(ValueError("\n"))
        # Assert
        assert result == "ValueError"


class TestRunMain:
    def test_returns_the_exit_code_of_fn(self):
        # Arrange
        fake = FakeIo()
        # Act
        code = mod.run_main(lambda: 2, io=fake.io())
        # Assert
        assert (code, fake.out, fake.err) == (2, [], [])

    def test_returns_0_when_fn_returns_nothing(self):
        # Arrange
        fake = FakeIo()
        # Act
        code = mod.run_main(lambda: None, io=fake.io())
        # Assert
        assert code == 0

    def test_prints_one_stderr_line_and_returns_the_fail_code_on_error(self):
        # Arrange
        fake = FakeIo()
        # Act
        code = mod.run_main(boom("denied\nmore"), label="gate", fail_code=2, io=fake.io())
        # Assert
        assert (code, fake.err, fake.out) == (2, ["cdk gate: denied\n"], [])

    def test_defaults_to_label_hook_and_exit_1(self):
        # Arrange
        fake = FakeIo()
        # Act
        code = mod.run_main(boom("x"), io=fake.io())
        # Assert
        assert (code, fake.err) == (1, ["cdk hook: x\n"])

    def test_fail_code_0_prints_a_system_message_on_stdout_and_nothing_on_stderr(self):
        # Arrange
        fake = FakeIo()
        # Act
        code = mod.run_main(boom(), label="stop", fail_code=0, io=fake.io())
        # Assert
        assert (code, fake.out, fake.err) == (0, ['{"systemMessage":"cdk stop: denied"}\n'], [])


class TestReadStdin:
    def test_reads_all_of_a_stream(self):
        # Arrange
        stream = io.StringIO("hello")
        # Act
        result = mod.read_stdin(stream)
        # Assert
        assert result == "hello"

    def test_returns_an_empty_string_for_an_empty_stream(self):
        # Arrange / Act
        result = mod.read_stdin(io.StringIO(""))
        # Assert
        assert result == ""


class TestReadJsonStdin:
    def test_parses_an_object(self):
        # Arrange / Act
        result = mod.read_json_stdin(lambda: '{"a":1}')
        # Assert
        assert result == {"a": 1}

    def test_parses_an_object_with_non_ascii_text(self):
        # Arrange / Act
        result = mod.read_json_stdin(lambda: '{"a":"é"}')
        # Assert
        assert result == {"a": "é"}

    @pytest.mark.parametrize("text", ["", "not json", "{"])
    def test_raises_on_empty_or_invalid_json(self, text):
        # Arrange / Act / Assert
        with pytest.raises(json.JSONDecodeError):
            mod.read_json_stdin(lambda: text)

    @pytest.mark.parametrize("text", ["[]", "1", "null", '"s"'])
    def test_raises_when_the_json_is_not_an_object(self, text):
        # Arrange / Act / Assert
        with pytest.raises(TypeError, match="not a JSON object"):
            mod.read_json_stdin(lambda: text)


def resolve(data=None, env=None, cwd="/proc/cwd", prefer=None):
    return mod.project_dir(data, env=env or {}, cwd=lambda: cwd, realpath=lambda p: "real:" + p, prefer=prefer)


class TestProjectDir:
    def test_prefers_the_env_variable(self):
        # Arrange / Act
        result = resolve({"cwd": "/event"}, {"CLAUDE_PROJECT_DIR": "/env"})
        # Assert
        assert result == "real:/env"

    def test_falls_back_to_the_event_cwd(self):
        # Arrange / Act
        result = resolve({"cwd": "/event"})
        # Assert
        assert result == "real:/event"

    def test_prefer_cwd_puts_the_event_cwd_first(self):
        # Arrange / Act
        result = resolve({"cwd": "/event"}, {"CLAUDE_PROJECT_DIR": "/env"}, prefer="cwd")
        # Assert
        assert result == "real:/event"

    def test_skips_an_empty_env_variable(self):
        # Arrange / Act
        result = resolve({"cwd": "/event"}, {"CLAUDE_PROJECT_DIR": ""})
        # Assert
        assert result == "real:/event"

    @pytest.mark.parametrize("data", [None, {}, {"cwd": 5}, {"cwd": ""}])
    def test_uses_the_process_cwd_without_a_usable_event_cwd(self, data):
        # Arrange / Act
        result = resolve(data, cwd="/proc")
        # Assert
        assert result == "real:/proc"

    def test_lets_a_realpath_error_bubble(self):
        # Arrange
        def missing(_path):
            raise FileNotFoundError("gone")

        # Act / Assert
        with pytest.raises(FileNotFoundError):
            mod.project_dir({"cwd": "/x"}, env={}, realpath=missing)


class TestContextOutput:
    def test_wraps_the_text_for_the_event(self):
        # Arrange / Act
        result = mod.context_output("PostToolUse", "hi")
        # Assert
        assert result == {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "hi"}}

    def test_puts_extra_fields_before_the_hook_output(self):
        # Arrange / Act
        result = mod.context_output("Stop", "hi", {"systemMessage": "m"})
        # Assert
        assert list(result) == ["systemMessage", "hookSpecificOutput"]

    def test_caps_the_text_at_max(self):
        # Arrange / Act
        result = mod.context_output("Stop", "x" * (mod.MAX + 5))
        # Assert
        assert len(result["hookSpecificOutput"]["additionalContext"]) == mod.MAX

    def test_keeps_text_at_the_cap_whole(self):
        # Arrange / Act
        result = mod.context_output("Stop", "é" * mod.MAX)
        # Assert
        assert result["hookSpecificOutput"]["additionalContext"] == "é" * mod.MAX


class TestStopOutput:
    def test_carries_the_system_message_and_the_reason(self):
        # Arrange / Act
        result = mod.stop_output("msg", "why")
        # Assert
        assert result == {
            "systemMessage": "msg",
            "hookSpecificOutput": {"hookEventName": "Stop", "additionalContext": "why"},
        }

    def test_caps_the_reason(self):
        # Arrange / Act
        result = mod.stop_output("m", "y" * 9000)
        # Assert
        assert len(result["hookSpecificOutput"]["additionalContext"]) == mod.MAX


class TestResult:
    def test_decodes_output_as_utf8(self):
        # Arrange
        result = mod.Result(0, "é".encode(), "ü".encode())
        # Act / Assert
        assert (result.out, result.err) == ("é", "ü")

    def test_replaces_undecodable_bytes(self):
        # Arrange
        result = mod.Result(0, b"\xff")
        # Act / Assert
        assert result.out == "�"

    def test_is_ok_with_status_0_and_no_error(self):
        # Arrange / Act / Assert
        assert mod.Result(0).ok is True

    @pytest.mark.parametrize("result", [mod.Result(1), mod.Result(None), mod.Result(0, error=OSError("x"))])
    def test_is_not_ok_on_a_nonzero_status_or_an_error(self, result):
        # Arrange / Act / Assert
        assert result.ok is False
