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

    def test_ignore_paths_are_searched_again_after_the_install(self, skill):
        # Arrange
        steps = read(skill, "SKILL.md").split("\n## Workflow\n", 1)[1]
        # Act
        order = (steps.index("**Install.**"), steps.index("un `ignore-paths` again"))
        # Assert
        assert order == tuple(sorted(order))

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

    def test_the_no_redundant_rule_names_both_exceptions(self, skill):
        # Arrange
        rule = next(line for line in read(skill, "SKILL.md").splitlines() if line.startswith("- No redundant config:"))
        # Act
        references = [read(skill, "references", name) for name in ("configs.md", "ignores.md")]
        # Assert
        assert "Two exceptions: ignore paths (next rule), and the smallest valid file that records an answer" in rule
        assert all("is an exception to the no-redundant" in text for text in references)
        assert not any("the one exception to the no-redundant" in text for text in references)

    def test_yes_takes_the_catalog_default_for_a_setup_choice(self, skill):
        # Arrange
        lines = read(skill, "SKILL.md").splitlines()
        # Act
        flags = next(line for line in lines if line.startswith("- Flags:"))
        no_ask = next(line for line in lines if line.startswith("- No-ask rule:"))
        # Assert
        assert "(setup choices: the catalog default, per `configs.md` `## Setup choices`), assumptions" in flags
        assert no_ask.endswith("Only `--yes` takes the Recommended option, or for a setup choice the catalog default.")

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

    @pytest.mark.parametrize(
        "rule",
        [
            (
                "the option with the highest `grill.md` total is Recommended and comes first in the question; "
                "an equal top total goes to the catalog default or, when the default is not among the tied options, "
                "to the earliest of them in the row."
            ),
            'Top two ≤5 points apart → still mark the top total, and say "close call".',
            "The totals come from the repo facts and the tool's docs.",
            "That an option is this skill's default is never a criterion, a score, or a stated reason.",
            (
                "`--yes` asks nothing, takes the catalog default (the first option of the row), "
                "and lists it under `Choices:` as `default`."
            ),
            "| Tool | Choice | Options, default first | When asked |",
        ],
    )
    def test_the_highest_total_is_recommended(self, skill, rule):
        # Arrange / Act
        rules = section(read(skill, "references", "configs.md"), "Setup choices")
        # Assert
        assert rule in rules
        assert "Recommended because" not in rules
        assert "Recommended, because" not in rules

    def test_grill_does_not_fix_setup_choices(self, skill):
        # Arrange / Act
        rules = section(read(skill, "references", "grill.md"), "Recommend")
        # Assert
        assert "- A Recommended option fixed by SKILL.md or a reference overrides this section." in rules
        assert "- Setup choices are not fixed: the top total is Recommended, also on a close call" in rules

    def test_the_output_calls_an_unasked_choice_default(self, skill):
        # Arrange / Act
        lines = section(read(skill, "SKILL.md"), "Output").splitlines()
        # Assert
        assert "Choices: <tool: answer (chosen | default | derived)>, … | none" in lines

    def test_an_eval_covers_a_choice_the_score_decides(self, skill):
        # Arrange
        lines = read(skill, "references", "evals.md").splitlines()
        # Act
        rows = [line for line in lines if line.startswith("| choice-follows-score |")]
        # Assert
        assert len(rows) == 1
        assert "highest total in the shown table is the one marked Recommended and listed first" in rows[0]
        assert "never cites the skill's default as a reason" in rows[0]


@pytest.mark.parametrize("skill", SETUPS)
class TestIgnorePaths:
    def test_come_from_the_repository_only(self, skill):
        # Arrange / Act
        rules = section(read(skill, "references", "ignores.md"), "How the paths are found")
        # Assert
        assert "Never take a path from a tool's documented default skips, from a generic list, or from memory." in rules
        assert "Write the path even when the tool skips it by default or git ignores it." in rules

    def test_no_list_of_default_skips_is_left(self, skill):
        # Arrange / Act
        text = read(skill, "references", "ignores.md")
        # Assert
        assert "Skips on its own" not in text
        assert "## Candidate paths" not in text

    def test_a_root_path_has_its_own_form_per_tool(self, skill):
        # Arrange
        table = section(read(skill, "references", "ignores.md"), "Entry forms")
        # Act
        rows = [
            line.strip("| ").split(" | ") for line in table.splitlines() if line.startswith("| `") or "build" in line
        ]
        # Assert
        assert len([row for row in rows if len(row) == 3]) > 6
        assert all(row[1] != row[2] for row in rows if len(row) == 3)

    @pytest.mark.parametrize(
        "rule",
        [
            "Escape special characters of a path: `[ ] * ? { }` and a leading `#` or `!`",
            "A single file in the git root is `./<file>` in Ruff and Flake8",
            "as `**/*.gen.yaml` in glob lists, and as each file in `found`",
        ],
    )
    def test_entry_forms_cover_special_paths(self, skill, rule):
        # Arrange / Act
        rules = section(read(skill, "references", "ignores.md"), "Entry forms")
        # Assert
        assert rule in rules

    def test_the_swift_tools_have_an_any_depth_form(self, skill):
        # Arrange
        rules = section(read(skill, "references", "ignores.md"), "Entry forms")
        # Act
        rows = {line.split("`")[0].strip("| "): line for line in rules.splitlines() if line.startswith("| ")}
        # Assert
        assert rows["SwiftLint" if skill == "setup-linters" else "SwiftFormat"].endswith("| `build` | `**/build` |")
        assert rows["Buf"].endswith("| each directory in `found` |")

    def test_a_partly_ignored_directory_gets_an_open_item_only(self, skill):
        # Arrange
        rules = section(read(skill, "references", "ignores.md"), "How the paths are found")
        # Act
        rule = next(line for line in rules.splitlines() if "`partly git-ignored`" in line)
        # Assert
        assert "Write no entry" in rule
        assert "one `Open:` item" in rule
        assert "submodules" in rules

    def test_both_skills_find_them_the_same_way(self, skill):
        # Arrange
        linters = section(read("setup-linters", "references", "ignores.md"), "How the paths are found")
        # Act
        rules = section(read(skill, "references", "ignores.md"), "How the paths are found")
        # Assert
        assert rules == linters


@pytest.mark.parametrize("skill", SETUPS)
class TestRecommendedConfiguration:
    def test_is_identified_before_the_install(self, skill):
        # Arrange
        steps = read(skill, "SKILL.md").split("\n## Workflow\n", 1)[1]
        # Act
        order = (steps.index("**Recommended configuration.**"), steps.index("**Install.**"))
        # Assert
        assert order == tuple(sorted(order))

    def test_every_catalog_tool_has_an_official_source(self, skill):
        # Arrange
        text = read(skill, "references", "configs.md")
        lines = section(text, "Config files and defaults").splitlines()
        tools = [line[2:].split(" — ", 1)[0].split(" (", 1)[0] for line in lines if line.startswith("- ")]
        sources = section(text, "Sources")
        no_config = {"Vue, GraphQL, MDX"}
        # Act
        missing = [tool for tool in tools if tool not in sources and tool not in no_config]
        # Assert
        assert len(tools) > 15
        assert missing == []

    def test_a_first_config_is_checked_against_its_official_page(self, skill):
        # Arrange
        text = read(skill, "references", "configs.md")
        # Act
        rules = section(text, "Recommended configuration")
        # Assert
        assert "No web read is needed" not in text
        assert "For each tool whose config this run writes for the first time, read its page in `## Sources`" in rules
        assert "`source: <URL> (read)` or `source: <URL> (catalog)`" in rules
        assert "A run that writes no new config reads nothing." in rules

    def test_the_sources_section_names_the_same_moment_to_read(self, skill):
        # Arrange / Act
        sources = section(read(skill, "references", "configs.md"), "Sources")
        # Assert
        assert "Read one only when" not in sources
        assert "when this run writes its config for the first time" in sources

    def test_the_plan_is_written_before_the_first_install_or_write(self, skill):
        # Arrange
        plan = section(read(skill, "references", "flow.md"), "Plan")
        text = read(skill, "SKILL.md")
        # Act
        step = next(line for line in text.splitlines() if "**Recommended configuration.**" in line)
        install = next(line for line in text.splitlines() if "**Install.**" in line)
        # Assert
        gate = "No install or write call before `plan` exits 0. Run exactly the install commands it printed."
        assert install.split("**Install.** ", 1)[1].startswith(gate)
        assert text.count(gate) == 1
        number = step.split(".", 1)[0]
        assert re.search(
            r"even when step \d had nothing to do, end the step by running `plan` .* with no wait\.$", step
        )
        assert "never by writing the plan as reply text" in step
        assert f"run it again, at most 3 times, then `Stopped: {number}: <first error line>`" in step
        assert plan.count("Run `plan` (`commands.md`) before the first install or write call") == 1
        assert "in the reply" not in plan
        assert not any("oing straight from the versions" in part for part in (text, plan))

    def test_the_plan_is_a_fixed_block(self, skill):
        # Arrange
        plan = section(read(skill, "references", "flow.md"), "Plan")
        expected = [
            "Plan:",
            "- Install: <tool version, ...; exact commands> | none",
            "- Create: <package.json and config or ignore files> | none",
            (
                "- <tool> (<type, ...>): <keys> | ignore paths: <...> | aligned with: <...> "
                "| source: <URL> (<read | catalog>)"
            ),
        ]
        if skill == "setup-linters":
            expected.append("- Turned off: <rule, reason> | none")
        expected.append("Config sources: <tool: URL (read | catalog), ...> | none")
        # Act
        block = plan.split("```text\n", 1)[1].split("\n```", 1)[0]
        # Assert
        assert block.splitlines() == expected

    def test_the_plan_names_the_paths_the_install_will_create(self, skill):
        # Arrange
        plan = section(read(skill, "references", "flow.md"), "Plan")
        # Act
        rules = section(read(skill, "references", "configs.md"), "Recommended configuration")
        # Assert
        assert "`node_modules/ (after install)` and `package-lock.json (after install)` for npm" in rules
        assert 'Never a placeholder such as "paths found after install"' in rules
        assert "the ignore step writes what `ignore-paths` finds then, nothing else" in rules
        assert "The ignore file or config that will hold the `(after install)` paths is in it." in plan

    def test_the_plan_covers_the_types_of_the_files_it_creates(self, skill):
        # Arrange
        plan = section(read(skill, "references", "flow.md"), "Plan")
        # Act
        step = next(line for line in read(skill, "SKILL.md").splitlines() if re.match(r"\d+\. \*\*Choose ", line))
        # Assert
        assert plan.count("The type of each file in `create` is in the `types` of one tool, or it is a no-tool") == 1
        assert "gets its tool, versions, and setup choices before `plan` runs" in plan
        assert "a type only this run's own files add gets its" in step

    def test_the_plan_is_skipped_when_no_tool_is_chosen_or_kept(self, skill):
        # Arrange / Act
        step = next(line for line in read(skill, "SKILL.md").splitlines() if "**Recommended configuration.**" in line)
        # Assert
        assert "No tool chosen or kept → skip `plan`." in step

    def test_the_resolve_step_fixes_only_an_invalid_config(self, skill):
        # Arrange / Act
        rules = section(read(skill, "references", "flow.md"), "Resolve")
        # Assert
        assert "Fix a config this run wrote only when it is invalid, then" in rules

    def test_the_plan_script_is_a_named_and_allowed_command(self, skill):
        # Arrange
        text = read(skill, "SKILL.md")
        script = "${CLAUDE_SKILL_DIR}/scripts/plan.py"
        # Act
        row = next(
            line for line in read(skill, "references", "commands.md").splitlines() if line.startswith("| `plan` |")
        )
        # Assert
        assert f"`python3 {script} <<'PLAN'`" in row
        assert f"Bash(python3 {script} *)" in text.split("\n---\n", 1)[0]
        assert re.search(rf"run, never read\), see `{re.escape(script)}`", section(text, "Files"))

    def test_the_report_takes_the_config_sources_from_the_plan_output(self, skill):
        # Arrange / Act
        step = next(line for line in read(skill, "SKILL.md").splitlines() if "**Report.**" in line)
        # Assert
        assert "`Config sources:` is the last line of the last `plan` output" in step

    def test_the_output_names_the_config_sources_after_the_configs(self, skill):
        # Arrange
        lines = section(read(skill, "SKILL.md"), "Output").splitlines()
        # Act
        after = [lines[i + 1] for i, line in enumerate(lines) if line.startswith("Configs: ")]
        # Assert
        assert after[0] == "Config sources: <tool: URL (read | catalog), …> | none"
        assert re.fullmatch(r"Config sources: \w+: https://\S+ \((read|catalog)\).*", after[1])


@pytest.mark.parametrize("skill", SETUPS)
class TestReport:
    def test_the_own_output_block_ends_the_final_message(self, skill):
        # Arrange / Act
        step = next(line for line in read(skill, "SKILL.md").splitlines() if "**Report.**" in line)
        # Assert
        assert "This Output block is always the last thing in the final message" in step
        assert "print it once, after `cdk:record-open-items` returns" in step
        assert "again" not in step
        assert "never stand in for this skill's own" in step

    def test_a_headless_run_stops_also_with_no_open_question(self, skill):
        # Arrange / Act
        rule = next(line for line in read(skill, "SKILL.md").splitlines() if line.startswith("- No-ask rule:"))
        # Assert
        assert "also holds when no question is open: stop before the first install or write" in rule

    def test_a_failed_install_names_the_step_number_and_the_bare_error_line(self, skill):
        # Arrange
        text = read(skill, "SKILL.md")
        rules = section(text, "Rules")
        # Act
        number = re.search(r"^(\d+)\. \*\*Install\.\*\*", text, re.MULTILINE)[1]
        # Assert
        assert "`<step>` is always the step number" in rules
        assert "after a failure only the first error line follows, unchanged, as in" in rules
        assert f"as in `Stopped: {number}: npm error code E500`" in rules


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

    def test_php_codesniffer_accepts_the_braces_per_cs_writes(self):
        # Arrange / Act
        text = read("setup-linters", "references", "formatter-conflicts.md")
        # Assert
        assert "PSR2.Classes.ClassDeclaration.OpenBraceNewLine" in text
        assert "Squiz.Functions.MultiLineFunctionDeclaration.BraceOnSameLine" in text
        assert "Squiz.WhiteSpace.ScopeClosingBrace.ContentBefore" in text

    @pytest.mark.parametrize(
        ("skill", "tool", "first"),
        [
            ("setup-linters", "yamllint", "not checked"),
            ("setup-linters", "typescript-eslint", "`recommended`"),
            ("setup-formatters", "PHP-CS-Fixer", "`@PER-CS`"),
            ("setup-formatters", "clang-format", "LLVM"),
        ],
    )
    def test_the_catalog_default_comes_first(self, skill, tool, first):
        # Arrange
        rules = section(read(skill, "references", "configs.md"), "Setup choices")
        # Act
        row = next(line for line in rules.splitlines() if line.startswith(f"| {tool} |"))
        # Assert
        assert row.split(" | ")[2].startswith(first)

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

    def test_the_hadolint_config_passes_the_yamllint_config(self):
        # Arrange
        lines = section(read("setup-linters", "references", "configs.md"), "Config files and defaults").splitlines()
        # Act
        line = next(line for line in lines if line.startswith("- hadolint — "))
        # Assert
        assert "The file starts with `---`, so the yamllint config of this skill accepts it" in line

    def test_the_formatter_setup_never_edits_a_linter_config(self):
        # Arrange / Act
        text = read("setup-formatters", "references", "linter-alignment.md")
        # Assert
        assert "This skill never edits a linter config" in text
