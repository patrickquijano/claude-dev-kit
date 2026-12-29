import re

import pytest
from support import ROOT

SETUPS = ["setup-linters", "setup-formatters"]


def read(*parts):
    return ROOT.joinpath("skills", *parts).read_text(encoding="utf-8")


def section(text, title):
    return text.split(f"\n## {title}\n", 1)[1].split("\n## ", 1)[0]


def catalog_types(skill):
    """Catalog lines as a map of type name to its backticked keys."""
    lines = section(read(skill, "references", "tools.md"), "Candidates by file type").splitlines()
    heads = [line[2:].split(" — ", 1)[0] for line in lines if line.startswith("- ")]
    return {head.split(" (`", 1)[0]: re.findall(r"`([^`]+)`", head) for head in heads}


class TestSharedRules:
    def test_both_catalogs_list_the_same_file_types(self):
        # Arrange
        linters = catalog_types("setup-linters")
        # Act
        formatters = catalog_types("setup-formatters")
        # Assert
        assert len(linters) > 20
        assert linters == formatters

    def test_both_skills_place_the_inventory_the_same_way(self):
        # Arrange
        linters = section(read("setup-linters", "references", "tools.md"), "Inventory")
        # Act
        formatters = section(read("setup-formatters", "references", "tools.md"), "Inventory")
        # Assert
        assert linters == formatters


@pytest.mark.parametrize("skill", SETUPS)
class TestIdempotence:
    def test_detect_runs_the_inventory_before_the_spawn(self, skill):
        # Arrange
        step = next(line for line in read(skill, "SKILL.md").splitlines() if line.startswith("2. **Detect.**"))
        # Act
        order = (step.index("Run `file-types`"), step.index("Spawn the analyst"))
        # Assert
        assert order == tuple(sorted(order))

    def test_ignores_are_globbed_again_after_the_install(self, skill):
        # Arrange
        text = read(skill, "SKILL.md")
        # Act
        found = re.search(r"re-glob the `ignores\.md` candidate paths", text, re.IGNORECASE)
        # Assert
        assert found

    def test_the_resolve_step_ends_with_the_settle_check(self, skill):
        # Arrange
        rules = section(read(skill, "references", "flow.md"), "Reconcile")
        # Act
        step = next(line for line in read(skill, "SKILL.md").splitlines() if "**Resolve.**" in line)
        # Assert
        assert "settle check" in step
        assert "`not settled: <file>: <key or entry>`" in rules

    def test_never_removes_or_upgrades(self, skill):
        # Arrange / Act
        rules = section(read(skill, "references", "flow.md"), "Reconcile")
        # Assert
        assert "Never remove a key, entry, file, or package, and never upgrade an installed tool" in rules

    def test_a_rerun_keeps_a_differing_config_without_a_question(self, skill):
        # Arrange
        rules = section(read(skill, "references", "flow.md"), "Reconcile")
        # Act
        row = next(line for line in rules.splitlines() if line.startswith("| Default key missing or different"))
        # Assert
        assert "A re-run that adds none: keep it with no question" in row


@pytest.mark.parametrize("skill", SETUPS)
class TestSetupChoices:
    def test_never_writes_redundant_config(self, skill):
        # Arrange / Act
        rule = next(line for line in read(skill, "SKILL.md").splitlines() if line.startswith("- No redundant config:"))
        # Assert
        assert "restates the tool's own default" in rule
        assert "No key left → write no file" in rule

    def test_choices_are_asked_only_for_a_tool_with_no_config(self, skill):
        # Arrange / Act
        rules = section(read(skill, "references", "configs.md"), "Setup choices")
        # Assert
        assert "Asked only for a tool with no config on disk" in rules

    def test_every_choice_offers_at_least_two_options(self, skill):
        # Arrange
        rules = section(read(skill, "references", "configs.md"), "Setup choices")
        rows = [re.split(r"(?<!\\)\|", line)[1:-1] for line in rules.splitlines() if line.startswith("| ")][2:]
        # Act
        counts = {row[0].strip(): len(row[2].split("\\|")) for row in rows}
        # Assert
        assert len(counts) >= 5
        assert all(2 <= count <= 4 for count in counts.values()), counts


CHECKS_WITHOUT_CACHE = [
    ("setup-linters", "configs.md", "ruff check --no-cache ."),
    ("setup-linters", "configs.md", "mypy --cache-dir /dev/null ."),
    ("setup-linters", "commands.md", "ruff format --no-cache --check ."),
    ("setup-formatters", "configs.md", "ruff format --no-cache --check ."),
    ("setup-formatters", "configs.md", "--using-cache=no"),
]


class TestAlignment:
    def test_prettier_gets_single_quotes_and_no_trailing_commas_only(self):
        # Arrange / Act
        text = read("setup-formatters", "references", "configs.md")
        # Assert
        assert '`{ "singleQuote": true, "trailingComma": "none" }`' in text
        assert '"printWidth"' not in text
        assert '"proseWrap"' not in text

    @pytest.mark.parametrize("skill", SETUPS)
    def test_a_binary_on_this_machine_never_outranks_the_repo(self, skill):
        # Arrange / Act
        text = read(skill, "references", "configs.md")
        # Assert
        assert "belongs to the machine, not the repo: it fills a role only when it is the role's first" in text
        assert "no config or manifest in the repo names another one" in text

    def test_the_yamlfmt_config_stays_within_a_line_length_limit(self):
        # Arrange / Act
        rules = section(read("setup-formatters", "references", "configs.md"), "YAML alignment")
        # Assert
        assert "puts each `formatter` key on its own line" in rules

    def test_both_skills_name_the_same_hand_over_writes(self):
        # Arrange
        flows = [read(skill, "references", "flow.md") for skill in SETUPS]
        # Act
        found = [re.search(r"A hand-over write happens once.*?both skills write nothing\.", text) for text in flows]
        # Assert
        assert all(found)
        assert found[0].group() == found[1].group()

    @pytest.mark.parametrize(("skill", "file", "command"), CHECKS_WITHOUT_CACHE)
    def test_a_check_leaves_no_cache_a_later_run_would_ignore(self, skill, file, command):
        # Arrange / Act
        text = read(skill, "references", file)
        # Assert
        assert command in text

    def test_flake8_takes_its_width_from_black(self):
        # Arrange / Act
        text = read("setup-linters", "references", "formatter-conflicts.md")
        # Assert
        assert "set `max-line-length` to Black's `line-length` (88 when unset)" in text

    def test_yamllint_accepts_the_braces_prettier_writes(self):
        # Arrange / Act
        text = read("setup-linters", "references", "configs.md")
        # Assert
        assert "`braces: {max-spaces-inside: 1}`" in text

    def test_the_formatter_setup_never_edits_a_linter_config(self):
        # Arrange / Act
        text = read("setup-formatters", "references", "linter-alignment.md")
        # Assert
        assert "This skill never edits a linter config" in text
