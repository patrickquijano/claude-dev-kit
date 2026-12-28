from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SETUPS = [("setup-linters", "Name a linter"), ("setup-formatters", "Name a formatter")]


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


def line_with(text, start):
    return next(line for line in text.splitlines() if line.startswith(start))


class TestCodeReviewerSecretBearingDeletion:
    def test_the_deleted_file_rule_cites_a_secret_bearing_file_by_path_only(self):
        # Arrange
        agent = read("agents", "code-reviewer.md")
        # Act
        rule = line_with(agent, "   - A file the diff deletes")
        # Assert
        assert "look secret-bearing is never quoted: cite its path only." in rule
        assert "counts as its quoted evidence, so the finding is not downgraded for lack of a quote." in rule

    def test_the_self_check_does_not_drop_a_path_only_finding(self):
        # Arrange
        agent = read("agents", "code-reviewer.md")
        # Act
        step = line_with(agent, "9. Self-check")
        # Assert
        assert "a secret-bearing deleted file is checked by its path" in step


class TestAnalyzerCwdInput:
    def test_task_step_1_declares_cwd_with_root_as_the_default(self):
        # Arrange
        agent = read("agents", "format-lint-analyzer.md")
        # Act
        step = line_with(agent, "1. Inputs")
        # Assert
        assert "optional `cwd` (working directory for package-dir resolution; default root)" in step

    def test_detect_resolves_the_package_dir_from_cwd(self):
        # Arrange
        agent = read("agents", "format-lint-analyzer.md")
        # Act
        step = line_with(agent, "5. `detect`, package manager")
        # Assert
        assert "the nearest dir with a `package.json` from `cwd` up to root" in step

    @pytest.mark.parametrize("skill", [name for name, _ in SETUPS])
    def test_each_setup_skill_passes_cwd_to_the_detect_spawn(self, skill):
        # Arrange
        flow = read("skills", skill, "references", "flow.md")
        skill_md = read("skills", skill, "SKILL.md")
        # Act
        brief = line_with(flow, "Spawn the `cdk:format-lint-analyzer`")
        spawn_input = line_with(skill_md, "- Spawn input:")
        # Assert
        assert "`cwd: <the start directory, absolute>`" in brief
        assert "the detect spawn also takes `cwd`" in spawn_input


class TestToolNameAskHasTwoOptions:
    @pytest.mark.parametrize(("skill", "name_option"), SETUPS)
    def test_the_ask_offers_skip_first_and_lists_a_skipped_type_under_open(self, skill, name_option):
        # Arrange
        flow = read("skills", skill, "references", "flow.md")
        # Act
        found = f"offers `Skip this type` (Recommended) and `{name_option}`" in flow
        skipped = "no name given, or `--yes` → skip the type and list it under `Open:`." in flow
        # Assert
        assert found
        assert skipped

    @pytest.mark.parametrize("skill", [name for name, _ in SETUPS])
    def test_a_one_answer_choice_is_taken_without_a_question(self, skill):
        # Arrange
        skill_md = read("skills", skill, "SKILL.md")
        # Act
        rule = line_with(skill_md, "- Decision questions:")
        # Assert
        assert "A choice with one possible answer is taken without a question" in rule


class TestSpecKitNoAskRule:
    def test_names_its_only_ask_so_a_headless_run_without_one_goes_on(self):
        # Arrange
        skill_md = read("skills", "setup-spec-kit", "SKILL.md")
        # Act
        rule = line_with(skill_md, "- No-ask rule:")
        # Assert
        assert "Its only ask is the project-rule conflict above" in rule
        assert "without one the no-ask stop never applies" in rule
