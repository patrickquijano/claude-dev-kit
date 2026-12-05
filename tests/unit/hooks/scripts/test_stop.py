import json

import pytest
from support import load_script

mod = load_script("hooks/scripts/stop.py")


def run(stdin, result):
    out, seen = [], []

    def handler(data):
        seen.append(data)
        return result

    code = mod.main(mod.Deps(read_stdin=lambda: stdin, write=out.append, format_lint_repo=handler))
    return code, out, seen


class TestMain:
    def test_prints_the_result_object(self):
        # Arrange
        stdin = '{"tool_input":{"file_path":"/a"}}'
        # Act
        code, out, seen = run(stdin, {"systemMessage": "✅ Format: a"})
        # Assert
        assert (code, out, seen) == (0, ['{"systemMessage":"✅ Format: a"}'], [{"tool_input": {"file_path": "/a"}}])

    @pytest.mark.parametrize("result", [None, {}])
    def test_prints_nothing_when_there_is_nothing_to_report(self, result):
        # Arrange / Act
        code, out, _seen = run("{}", result)
        # Assert
        assert (code, out) == (0, [])

    @pytest.mark.parametrize("stdin", ["", "nope", "[1]"])
    def test_raises_for_input_that_is_not_a_json_object(self, stdin):
        # Arrange / Act / Assert
        with pytest.raises((json.JSONDecodeError, TypeError)):
            run(stdin, None)

    def test_does_not_call_the_handler_for_bad_input(self):
        # Arrange
        seen = []
        deps = mod.Deps(read_stdin=lambda: "x", write=print, format_lint_repo=seen.append)
        # Act
        with pytest.raises(json.JSONDecodeError):
            mod.main(deps)
        # Assert
        assert seen == []
