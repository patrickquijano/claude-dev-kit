import pytest
from support import load_script

mod = load_script("hooks/scripts/lib/subagent_report.py")

GOOD = "Status: done\nChanged: a.py\nProof:\n- tests: exit 0\n- lint: exit 0\nDeviations: none\n"


class TestParseReport:
    def test_reads_the_status_and_each_proof_entry(self):
        # Arrange / Act
        result = mod.parse_report(GOOD)
        # Assert
        assert result["status"] == "done"
        assert [(p["name"], p["exit"], p["skipped"]) for p in result["proof"]] == [
            ("tests", 0, False),
            ("lint", 0, False),
        ]

    def test_reads_a_skipped_entry_with_its_reason(self):
        # Arrange
        text = "Status: partial\nProof:\n- tests: skipped (no runner)\n- lint: exit 1\n"
        # Act
        proof = mod.parse_report(text)["proof"]
        # Assert
        assert [(p["exit"], p["skipped"]) for p in proof] == [(None, True), (1, False)]

    def test_returns_no_status_and_no_proof_for_free_text(self):
        # Arrange / Act
        result = mod.parse_report("nothing here")
        # Assert
        assert result == {"status": None, "proof": []}

    def test_stops_the_proof_section_at_the_next_heading(self):
        # Arrange
        text = "Proof:\n- tests: exit 0\nPinned:\n- lint: exit 3\n"
        # Act
        proof = mod.parse_report(text)["proof"]
        # Assert
        assert [p["name"] for p in proof] == ["tests"]

    def test_keeps_an_unparseable_entry_with_a_null_exit(self):
        # Arrange / Act
        proof = mod.parse_report("Proof:\n- tests: passed\n")["proof"]
        # Assert
        assert (proof[0]["exit"], proof[0]["raw"]) == (None, "passed")


class TestProblems:
    def test_accepts_a_report_with_passing_proof(self):
        # Arrange / Act
        result = mod.problems(GOOD)
        # Assert
        assert result == []

    def test_accepts_skipped_entries_with_a_reason(self):
        # Arrange
        text = "Status: done\nProof:\n- tests: skipped (docs only)\n- lint: skipped (none)\n"
        # Act
        result = mod.problems(text)
        # Assert
        assert result == []

    def test_accepts_a_blocked_report(self):
        # Arrange / Act
        result = mod.problems("Status: blocked\nQuestion: which?\n")
        # Assert
        assert result == []

    def test_accepts_a_question_only_stop(self):
        # Arrange / Act
        result = mod.problems("Question: which file?\n")
        # Assert
        assert result == []

    def test_rejects_a_question_after_edits(self):
        # Arrange / Act
        result = mod.problems("Question: ok?\nChanged: a\n")
        # Assert
        assert "no `Proof:` entries" in result[0]

    def test_rejects_a_report_without_proof(self):
        # Arrange / Act
        result = mod.problems("Status: done\n")
        # Assert
        assert len(result) == 1

    def test_names_a_missing_lint_entry(self):
        # Arrange / Act
        result = mod.problems("Status: done\nProof:\n- tests: exit 0\n")
        # Assert
        assert result == ["the `Proof:` section has no `lint` entry"]

    @pytest.mark.parametrize("code", [1, 2, 127])
    def test_names_a_nonzero_exit(self, code):
        # Arrange
        text = f"Status: done\nProof:\n- tests: exit {code}\n- lint: exit 0\n"
        # Act
        result = mod.problems(text)
        # Assert
        assert result == [f"`Proof:` tests exited {code}"]

    def test_rejects_an_entry_that_is_neither_exit_nor_skipped(self):
        # Arrange
        text = "Status: done\nProof:\n- tests: passed\n- lint: exit 0\n"
        # Act
        result = mod.problems(text)
        # Assert
        assert result == ['`Proof:` tests entry "passed" is not `exit <n>` or `skipped (<reason>)`']
