import json
import re
import subprocess
import sys

from support import ROOT

SCRIPTS = ROOT / ".claude" / "skills" / "release-plugin" / "scripts"
SKILL = (ROOT / ".claude" / "skills" / "release-plugin" / "SKILL.md").read_text(encoding="utf-8")


def state(root, *args):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "release_state.py"), str(root), *args],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def handlers(stdin, *args):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "failure_handlers.py"), *args],
        input=stdin,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


class TestReleaseState:
    def test_mark_then_resume_round_trips_through_the_state_file(self, tmp_path):
        # Arrange
        state(tmp_path, "mark", "1", "done")
        state(tmp_path, "mark", "2", "done", '{"version":"1.0.0"}')
        # Act
        result = state(tmp_path, "resume")
        # Assert
        assert json.loads(result.stdout)["resume"] == 3
        assert (tmp_path / ".release" / "state.json").is_file()

    def test_a_legacy_file_is_migrated_and_removed_on_the_next_write(self, tmp_path):
        # Arrange
        legacy = tmp_path / ".release-state.json"
        legacy.write_text(json.dumps({"version": "1.0.0", "lastStep": 4}), encoding="utf-8")
        # Act
        marked = state(tmp_path, "mark", "5", "done")
        # Assert
        assert marked.returncode == 0
        assert not legacy.exists()
        assert json.loads(state(tmp_path, "resume").stdout)["resume"] == 6

    def test_a_disallowed_output_key_exits_1_with_one_stderr_line(self, tmp_path):
        # Arrange / Act
        result = state(tmp_path, "mark", "1", "done", '{"token":"x"}')
        # Assert
        assert result.returncode == 1
        assert result.stderr == "cdk release-state: key not allowed: token\n"

    def test_resume_without_state_exits_1(self, tmp_path):
        # Arrange / Act
        result = state(tmp_path, "resume")
        # Assert
        assert (result.returncode, json.loads(result.stdout)["resume"]) == (1, None)

    def test_clear_removes_the_state_directory(self, tmp_path):
        # Arrange
        state(tmp_path, "mark", "1", "done")
        # Act
        result = state(tmp_path, "clear")
        # Assert
        assert (result.returncode, (tmp_path / ".release").exists()) == (0, False)

    def test_a_relative_root_is_rejected(self):
        # Arrange / Act
        result = state("relative", "show")
        # Assert
        assert result.returncode == 1
        assert "absolute" in result.stderr


class TestFailureHandlers:
    def test_escalates_after_the_cap(self):
        # Arrange / Act
        result = handlers("not ok 1 - boom", "2", "npm", "test")
        # Assert
        assert json.loads(result.stdout)["action"] == "escalate"

    def test_records_each_retry_in_the_state_file(self, tmp_path):
        # Arrange
        first = handlers("not ok 1", str(tmp_path), "npm", "test")
        second = handlers("not ok 1", str(tmp_path), "npm", "test")
        # Act
        third = handlers("not ok 1", str(tmp_path), "npm", "test")
        # Assert
        actions = [json.loads(r.stdout)["action"] for r in (first, second, third)]
        assert actions == ["retry", "retry", "escalate"]

    def test_exits_2_without_a_command(self):
        # Arrange / Act
        result = handlers("", "0")
        # Assert
        assert result.returncode == 2


class TestSkillPolicy:
    def test_skill_drives_the_state_file_and_failure_handlers_not_the_legacy_file(self):
        # Arrange
        needles = [
            "release_state.py <root> mark",
            "failure_handlers.py <attempts> <command>",
            ".release/state.json",
            "python3 --version",
            "Bash(python3 ${CLAUDE_SKILL_DIR}/scripts/*)",
        ]
        # Act
        missing = [n for n in needles if n not in SKILL]
        # Assert
        assert missing == []
        assert "rm .release-state.json" not in SKILL

    def test_skill_allows_and_runs_the_repo_pnpm_scripts(self):
        # Arrange
        scripts = ["pnpm run format", "pnpm run lint", "pnpm test", "pnpm run audit"]
        # Act
        missing = [s for s in scripts if f"Bash({s})" not in SKILL]
        # Assert
        assert missing == []
        assert re.search(r"(?<!p)npm (run|test)\b", SKILL) is None

    def test_allowed_tools_grants_no_direct_ruff_command(self):
        # Arrange
        [allowed] = [line for line in SKILL.splitlines() if line.startswith("allowed-tools: ")]
        # Act
        ruff = re.findall(r"Bash\(ruff[^)]*\)", allowed)
        # Assert
        assert "Bash(pnpm run format)" in allowed
        assert ruff == []

    def test_skill_no_longer_mentions_node_scripts(self):
        # Arrange / Act
        stale = [n for n in (".mjs", "node ${CLAUDE_SKILL_DIR}") if n in SKILL]
        # Assert
        assert stale == []

    def test_rules_forbid_forcing_and_out_of_step_pushes(self):
        # Arrange
        rule = "Never push, merge, tag, or delete a branch outside the steps below; never `--force`"
        # Act
        forces = [line for line in SKILL.splitlines() if "git push" in line and "--force" in line]
        # Assert
        assert forces == []
        assert rule in SKILL
