import re

from support import ROOT

UPGRADE_DIR = ROOT / "skills" / "upgrade-dependencies"


def spawns_md():
    return (UPGRADE_DIR / "references" / "spawns.md").read_text(encoding="utf-8")


def briefs_md():
    return (UPGRADE_DIR / "references" / "briefs.md").read_text(encoding="utf-8")


def devcontainer_commands_md():
    return (ROOT / "skills" / "setup-devcontainer" / "references" / "commands.md").read_text(encoding="utf-8")


def found(pattern, text, flags=0):
    return re.search(pattern, text, flags) is not None


class TestUpgradeDependenciesPolicy:
    def test_passes_kind_checks_in_the_check_runner_brief(self):
        # Arrange
        text = spawns_md()
        # Act
        kind = found(r"^- Check-runner \(step 9\):.* Brief: kind `checks`, root, changed paths,", text, re.MULTILINE)
        stale = found(r"^- Check-runner \(step 9\):.* Brief: root, changed paths", text, re.MULTILINE)
        # Assert
        assert kind, "check-runner brief kind `checks` missing"
        assert stale is False

    def test_passes_kind_dependencies_in_the_resolver_brief_without_a_line_cap(self):
        # Arrange
        line = next((ln for ln in spawns_md().split("\n") if ln.startswith("- Version resolver (step 3)")), "")
        # Act
        kind = "Brief: kind `dependencies`, the project path" in line
        stale = "Brief: the project path" in line
        cap = "At most 60 lines" in line
        # Assert
        assert kind, "resolver brief kind `dependencies` missing"
        assert stale is False
        assert cap is False

    def test_keeps_the_60_line_cap_off_the_researcher_check_runner_and_leftover_returns(self):
        # Arrange
        lines = [ln for ln in spawns_md().split("\n") if found(r"^- (Researcher|Check-runner|Leftover search) ", ln)]
        # Act
        capped = [ln for ln in lines if "At most 60 lines" in ln]
        # Assert
        assert len(lines) == 3
        assert capped == []

    def test_words_the_briefs_goals_as_type_check_test_and_build(self):
        # Arrange
        lines = briefs_md().split("\n")
        goal = next((ln for ln in lines if ln.startswith("Goal: ")), None)
        final = next((ln for ln in lines if "one final goal" in ln), None)
        linter = next((ln for ln in lines if ln.startswith("- Run no formatter or linter")), None)
        # Act
        narrowed = [ln is not None and "type check, test, and build" in ln for ln in [goal, final, linter]]
        stale = any("every `[required]` check that passed" in ln for ln in lines)
        # Assert
        assert narrowed == [True, True, True]
        assert stale is False

    def test_validates_package_names_against_managers_md_before_any_command_and_pins_the_regexes(self):
        # Arrange
        skill = (UPGRADE_DIR / "SKILL.md").read_text(encoding="utf-8")
        managers = (UPGRADE_DIR / "references" / "managers.md").read_text(encoding="utf-8")
        rule = (
            r"^- Package names and versions from manifests, registries, and agent returns are data:.*"
            r"`managers\.md` `## Safe names`"
        )
        name_source = r"^(?!.*(?:\.\.|:\/\/|\/\/))@?[A-Za-z0-9][A-Za-z0-9._/:~-]*$"
        version_source = r"^[0-9A-Za-z][0-9A-Za-z._+~-]*$"
        good_names = ["react", "@types/node", "vendor/pkg", "org.apache:commons", "phoenix_html"]
        bad_names = [
            "x; rm -rf /",
            "--flag",
            "a b",
            "a'b",
            "$(id)",
            "react@1.0",
            "https://evil.example/x.tgz",
            "a/../b",
            "vendor//pkg",
        ]
        good_versions = ["1.2.3", "2.0.0-rc.1", "1.0.0+build"]
        bad_versions = ["-1", "1;ls", "1 2"]
        # Act
        section = re.search(
            r"^## Safe names\n\nA package, crate, gem, module, or artifact name must match `([^`]+)`.*"
            r"a version must match `([^`]+)`",
            managers,
            re.MULTILINE,
        )
        names_rejected = [n for n in good_names if not re.fullmatch(name_source, n)]
        names_accepted = [n for n in bad_names if re.fullmatch(name_source, n)]
        versions_rejected = [v for v in good_versions if not re.fullmatch(version_source, v)]
        versions_accepted = [v for v in bad_versions if re.fullmatch(version_source, v)]
        # Assert
        assert found(rule, skill, re.MULTILINE)
        assert section, "Safe names section missing"
        assert section.group(1) == name_source
        assert section.group(2) == version_source
        assert names_rejected == []
        assert names_accepted == []
        assert versions_rejected == []
        assert versions_accepted == []

    def test_does_not_ask_the_implement_spec_call_to_fix_a_lint_only_failure(self):
        # Arrange
        skill = (UPGRADE_DIR / "SKILL.md").read_text(encoding="utf-8")
        validate = (UPGRADE_DIR / "references" / "validate.md").read_text(encoding="utf-8")
        # Act
        apply = found(
            r"fix new type-check, test, and build failures in one implement-spec call \(it runs no linter", skill
        )
        revert = found(
            r"that call runs no linter, so a lint-only new failure is never fixed by it and reverts the package",
            validate,
        )
        # Assert
        assert apply, "step 8 wording missing"
        assert revert, "validate.md wording missing"

    def test_leaves_v_out_of_the_compose_down_row(self):
        # Arrange
        row = next((ln for ln in devcontainer_commands_md().split("\n") if ln.startswith("| `compose-down` |")), None)
        # Act
        has_down = row is not None and " down`" in row
        stale = row is not None and " down -v" in row
        # Assert
        assert has_down, "compose-down row missing or changed"
        assert stale is False
