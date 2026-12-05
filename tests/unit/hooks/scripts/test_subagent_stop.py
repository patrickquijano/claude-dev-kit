import json

import pytest
from support import load_script

mod = load_script("hooks/scripts/subagent_stop.py")

GOOD = "Status: done\nProof:\n- tests: exit 0\n- lint: exit 0\n"
BAD = "Status: done\nChanged: a\nProof:\n- tests: exit 1\n- lint: exit 0\n"


def run(event):
    out = []
    code = mod.main(mod.Deps(read_stdin=lambda: json.dumps(event), write=out.append))
    return code, out


class TestMain:
    def test_blocks_a_report_with_a_failing_proof(self):
        # Arrange / Act
        code, out = run({"last_assistant_message": BAD})
        # Assert
        decision = json.loads(out[0])
        assert (code, decision["decision"]) == (0, "block")
        assert decision["reason"].startswith("Proof gate: `Proof:` tests exited 1.")

    def test_blocks_a_report_without_proof(self):
        # Arrange / Act
        _code, out = run({"last_assistant_message": "Status: done\n"})
        # Assert
        assert "no `Proof:` entries" in json.loads(out[0])["reason"]

    def test_lets_a_passing_report_go(self):
        # Arrange / Act
        code, out = run({"last_assistant_message": GOOD})
        # Assert
        assert (code, out) == (0, [])

    def test_never_blocks_when_stop_hook_is_active(self):
        # Arrange / Act
        _code, out = run({"last_assistant_message": BAD, "stop_hook_active": True})
        # Assert
        assert out == []

    @pytest.mark.parametrize("event", [{}, {"last_assistant_message": None}, {"last_assistant_message": 5}])
    def test_ignores_an_event_without_a_text_report(self, event):
        # Arrange / Act
        _code, out = run(event)
        # Assert
        assert out == []

    def test_blocks_when_stop_hook_active_is_not_exactly_true(self):
        # Arrange / Act
        _code, out = run({"last_assistant_message": BAD, "stop_hook_active": "yes"})
        # Assert
        assert len(out) == 1
