import json

import pytest
from support import load_script

mod = load_script("hooks/scripts/session_start.py")


def run(stdin, handler=lambda data: {"echo": data}):
    out = []
    code = mod.main(mod.Deps(read_stdin=lambda: stdin, write=out.append, session_start=handler))
    return code, out


class TestMain:
    def test_prints_the_handler_result_as_one_json_object(self):
        # Arrange
        stdin = '{"source":"startup"}'
        # Act
        code, out = run(stdin)
        # Assert
        assert (code, json.loads(out[0])) == (0, {"echo": {"source": "startup"}})

    def test_keeps_non_ascii_text_unescaped(self):
        # Arrange / Act
        _code, out = run("{}", lambda _d: {"m": "✅"})
        # Assert
        assert out == ['{"m":"✅"}']

    @pytest.mark.parametrize("stdin", ["", "garbage", "[]"])
    def test_raises_for_input_that_is_not_a_json_object(self, stdin):
        # Arrange / Act / Assert
        with pytest.raises((json.JSONDecodeError, TypeError)):
            run(stdin)

    def test_lets_a_handler_error_bubble_without_printing(self):
        # Arrange
        out = []

        def boom(_data):
            raise RuntimeError("x")

        deps = mod.Deps(read_stdin=lambda: "{}", write=out.append, session_start=boom)
        # Act
        with pytest.raises(RuntimeError):
            mod.main(deps)
        # Assert
        assert out == []
