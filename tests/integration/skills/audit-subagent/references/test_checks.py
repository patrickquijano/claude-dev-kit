import re

from support import ROOT

SKILLS = ROOT / "skills"


def read(rel):
    return (SKILLS / rel).read_text(encoding="utf-8")


CHECKS = read("audit-subagent/references/checks.md")
SNAPSHOT = read("build-subagent/references/docs-snapshot.md")
CHECKER = read("build-subagent/scripts/check_agent.py")


def quoted(text):
    return re.findall(r'"([a-z]+)"', text)


def ticked(text):
    return re.findall(r"`([a-z]+)`", text)


def gate_rows(text):
    return [line for line in text.split("\n") if re.search(r"^\| v\d+\.\d+\.\d+ ", line)]


def gate_text(text):
    return "\n".join(gate_rows(text))


def f9_row(text):
    return next(line for line in text.split("\n") if line.startswith("| F9 "))


def f9_colors(text):
    return ticked(f9_row(text).split("|")[4])[:8]


def snapshot_colors(text):
    row = next(line for line in text.split("\n") if line.startswith("| `color`"))
    return ticked(row.split("|")[2])[:8]


class TestAuditSubagentChecksMdCopiedFacts:
    def test_the_f9_color_list_equals_the_docs_snapshot_and_check_agent(self):
        # Arrange
        checker_line = next(line for line in CHECKER.split("\n") if line.strip().startswith('"color": ['))
        # Act
        from_snapshot = snapshot_colors(SNAPSHOT)
        from_checker = quoted(checker_line[checker_line.index("[") :])
        from_checks = f9_colors(CHECKS)
        # Assert
        assert len(from_snapshot) == 8
        assert from_checker == from_snapshot
        assert from_checks == from_snapshot

    def test_the_version_gate_table_equals_the_docs_snapshot_table(self):
        # Arrange
        from_snapshot = gate_text(SNAPSHOT)
        # Act
        from_checks = gate_text(CHECKS)
        # Assert
        assert len(from_snapshot) > 0
        assert from_checks == from_snapshot

    def test_checks_md_names_no_build_subagent_path(self):
        # Arrange
        text = CHECKS
        # Act
        found = "build-subagent/" in text
        # Assert
        assert found is False

    def test_a_drifted_color_list_or_gate_row_is_detected(self):
        # Arrange
        gate_row = gate_rows(CHECKS)[0]
        version = re.search(r"^\| (v\d+\.\d+\.\d+) ", gate_row).group(1)
        f9_original = f9_row(CHECKS)
        color = ticked(f9_original.split("|")[4])[0]
        drifted = CHECKS.replace(gate_row, gate_row.replace(version, f"{version}9", 1), 1).replace(
            f9_original, f9_original.replace(f"`{color}`, ", "", 1), 1
        )
        # Act
        gates_match = gate_text(drifted) == gate_text(SNAPSHOT)
        colors_match = ",".join(f9_colors(drifted)) == ",".join(snapshot_colors(SNAPSHOT))
        # Assert
        assert gates_match is False
        assert colors_match is False
