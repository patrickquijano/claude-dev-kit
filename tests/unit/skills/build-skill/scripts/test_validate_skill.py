import json

import pytest
from support import load_script

mod = load_script("skills/build-skill/scripts/validate_skill.py")

GOOD_FM = "---\nname: demo\ndescription: Does a thing. Use when asked.\n---\n"
EXAMPLE = "\nExample:\n\n```text\nScope: x\n```\n"
TASK = f"## Output\n\n```text\nScope: x\nNext: /cdk:y | none\nResult: done\n```\n{EXAMPLE}"
CC = "Claude Code only. Uploads to claude.ai and the API reject unknown keys."
BASE = {"name": "demo", "description": "Does a thing. Use when asked."}


def ids(found):
    return [f["id"] for f in found]


def only(found, id_):
    return [f for f in found if f["id"] == id_]


def make_deps(files, **overrides):
    """Stub deps over an in-memory skill: `files` maps a relative path to its content."""
    out = {"logs": [], "errors": []}

    def read(path):
        key = next((k for k in files if path.endswith(f"/{k}")), None)
        if key is None:
            raise FileNotFoundError(path)
        return files[key]

    stubs = {
        "list": lambda _d: sorted(files),
        "read": read,
        "log": out["logs"].append,
        "error": out["errors"].append,
    }
    stubs.update(overrides)
    deps = mod.Deps(**stubs)
    deps.out = out
    return deps


class TestParseFrontmatter:
    def test_parses_scalars_quoted_strings_and_block_lists(self):
        # Arrange
        text = "---\nname: demo\nargument-hint: '[x]'\npaths:\n  - a/**\n  - b\n---\nbody"
        # Act
        fm = mod.parse_frontmatter(text)
        # Assert
        assert fm.fields == {"name": "demo", "argument-hint": "[x]", "paths": ["a/**", "b"]}
        assert (fm.end_line, fm.line_of["paths"]) == (7, 4)

    def test_joins_an_indented_continuation_onto_a_folded_value(self):
        # Arrange
        text = "---\ndescription: >\n  one\n  two\n---\n"
        # Act
        fm = mod.parse_frontmatter(text)
        # Assert
        assert fm.fields["description"] == "one two"

    def test_throws_when_line_1_is_not_a_fence(self):
        # Arrange
        text = "\n---\nname: x\n---\n"
        # Act / Assert
        with pytest.raises(mod.FrontmatterError):
            mod.parse_frontmatter(text)

    def test_throws_when_the_closing_fence_is_missing(self):
        # Arrange
        text = "---\nname: x\n"
        # Act / Assert
        with pytest.raises(mod.FrontmatterError, match="closing"):
            mod.parse_frontmatter(text)

    def test_accepts_a_double_quoted_value_holding_a_colon_and_space(self):
        # Arrange
        text = '---\ndescription: "a: b"\n---\n'
        # Act
        fm = mod.parse_frontmatter(text)
        # Assert
        assert fm.fields["description"] == "a: b"

    def test_accepts_a_single_quoted_value_holding_a_colon_and_space(self):
        # Arrange
        text = "---\nallowed-tools: 'Bash(x), Accept: x'\n---\n"
        # Act
        fm = mod.parse_frontmatter(text)
        # Assert
        assert fm.fields["allowed-tools"] == "Bash(x), Accept: x"

    @pytest.mark.parametrize(
        ("text", "message"),
        [
            ("---\ndescription: a: b\n---\n", 'line 2: plain value holds ": "; quote it'),
            ("---\nname: x\nallowed-tools: Bash(x), Accept: x\n---\n", 'line 3: plain value holds ": "; quote it'),
        ],
    )
    def test_throws_on_a_plain_value_holding_a_colon_and_space(self, text, message):
        # Arrange / Act / Assert
        with pytest.raises(mod.FrontmatterError) as err:
            mod.parse_frontmatter(text)
        assert str(err.value) == message


class TestCheckFrontmatter:
    def test_passes_a_valid_skill(self):
        # Arrange
        fields = {"name": "review-code", "description": "Reviews code. Use when asked."}
        # Act
        found = mod.check_frontmatter(fields, "review-code")
        # Assert
        assert found == []

    def test_warns_on_an_actor_suffix_without_erroring(self):
        # Arrange
        fields = {"name": "code-reviewer", "description": "x"}
        # Act
        found = mod.check_frontmatter(fields, "code-reviewer")
        # Assert
        assert [(f["id"], f["level"]) for f in found] == [("name-actor", "warning")]

    @pytest.mark.parametrize(
        "name",
        ["setup-devcontainer", "review-change-reviewer", "processing-pdfs", "processing-pdf-reader", "help-desk"],
    )
    def test_skips_the_warnings_for_a_verb_first_gerund_first_or_non_vague_name(self, name):
        # Arrange
        fields = {"name": name, "description": "x"}
        # Act
        found = mod.check_frontmatter(fields, name)
        # Assert
        assert found == []

    @pytest.mark.parametrize("name", ["demo-runner", "scanner", "pdf-processor"])
    def test_still_warns_on_an_actor_name_with_no_verb_first(self, name):
        # Arrange
        fields = {"name": name, "description": "x"}
        # Act
        found = mod.check_frontmatter(fields, name)
        # Assert
        assert ids(found) == ["name-actor"]

    @pytest.mark.parametrize("name", ["helper", "log-utils"])
    def test_warns_on_a_vague_whole_name_and_a_vague_name_part(self, name):
        # Arrange
        fields = {"name": name, "description": "x"}
        # Act
        found = mod.check_frontmatter(fields, name)
        # Assert
        assert "name-vague" in ids(found)
        assert all(f["level"] == "warning" for f in found)

    def test_errors_on_an_unknown_field(self):
        # Arrange
        fields = {"name": "demo", "description": "x", "colour": "red"}
        # Act
        found = mod.check_frontmatter(fields, "demo")
        # Assert
        assert ids(found) == ["unknown-field"]

    def test_errors_on_name_format_directory_mismatch_and_reserved_word(self):
        # Arrange
        fields = {"name": "My--claude", "description": "x"}
        # Act
        found = mod.check_frontmatter(fields, "other")
        # Assert
        assert sorted(ids(found)) == ["name-dir", "name-format", "name-reserved"]

    def test_errors_on_a_name_over_64_chars(self):
        # Arrange
        name = "a" * 65
        # Act
        found = mod.check_frontmatter({"name": name, "description": "x"}, name)
        # Assert
        assert ids(found) == ["name-length"]

    def test_errors_on_description_over_400_chars_and_combined_over_400(self):
        # Arrange
        fields = {
            "name": "demo",
            "description": "a" * 401,
            "when_to_use": "b" * 10,
            "compatibility": "Claude Code only",
        }
        # Act
        found = mod.check_frontmatter(fields, "demo")
        # Assert
        assert ids(found) == ["description-length", "listing-length"]

    @pytest.mark.parametrize(
        ("description", "when_to_use", "expected"),
        [(400, 0, []), (200, 201, ["listing-length"]), (200, 200, [])],
    )
    def test_enforces_the_400_char_limits_at_the_boundary(self, description, when_to_use, expected):
        # Arrange
        fields = {"name": "demo", "description": "a" * description, "compatibility": "Claude Code only"}
        if when_to_use:
            fields["when_to_use"] = "b" * when_to_use
        # Act
        found = mod.check_frontmatter(fields, "demo")
        # Assert
        assert ids(found) == expected

    @pytest.mark.parametrize("description", ["Runs after cdk:update-changelog.", "Spawned by the build skill."])
    def test_errors_on_a_plugin_qualified_name_or_a_spawned_by_phrase_in_the_description(self, description):
        # Arrange
        fields = {"name": "demo", "description": description}
        # Act
        found = mod.check_frontmatter(fields, "demo")
        # Assert
        assert ids(found) == ["description-reference"]

    @pytest.mark.parametrize(
        "description", ["Formats files: JSON, YAML. Use when chained.", "Runs at 10:30 and needs a skill."]
    )
    def test_allows_plain_colons_and_generic_words_in_the_description(self, description):
        # Arrange
        fields = {"name": "demo", "description": description}
        # Act
        found = mod.check_frontmatter(fields, "demo")
        # Assert
        assert ids(found) == []

    def test_errors_on_an_xml_tag_in_the_description_and_a_missing_name(self):
        # Arrange
        fields = {"description": "uses <b>bold</b>"}
        # Act
        found = mod.check_frontmatter(fields, "demo")
        # Assert
        assert ids(found) == ["name-missing", "description-xml"]

    def test_errors_on_a_missing_description(self):
        # Arrange
        fields = {"name": "demo"}
        # Act
        found = mod.check_frontmatter(fields, "demo")
        # Assert
        assert ids(found) == ["description-missing"]


class TestCheckFrontmatterNewChecks:
    def test_passes_a_third_person_description(self):
        # Arrange / Act
        found = mod.check_frontmatter(dict(BASE), "demo")
        # Assert
        assert "description-person" not in ids(found)

    def test_passes_io_and_web_words(self):
        # Arrange
        fields = {**BASE, "description": "Checks I/O on web assets. Use when asked."}
        # Act
        found = mod.check_frontmatter(fields, "demo")
        # Assert
        assert "description-person" not in ids(found)

    @pytest.mark.parametrize("description", ["Use this when you want a fix.", "I help with commits. Use when asked."])
    def test_errors_on_you_and_on_a_leading_i(self, description):
        # Arrange
        fields = {**BASE, "description": description}
        # Act
        found = mod.check_frontmatter(fields, "demo")
        # Assert
        assert "description-person" in ids(found)

    @pytest.mark.parametrize(
        "extra", [{"allowed-tools": "Read"}, {"disable-model-invocation": "true", "compatibility": CC}]
    )
    def test_passes_portable_keys_and_a_marked_claude_code_key(self, extra):
        # Arrange
        fields = {**BASE, **extra}
        # Act
        found = mod.check_frontmatter(fields, "demo")
        # Assert
        assert "compat-missing" not in ids(found)

    @pytest.mark.parametrize("extra", [{}, {"compatibility": "Needs git."}])
    def test_errors_without_compatibility_or_with_one_that_omits_claude_code(self, extra):
        # Arrange
        fields = {**BASE, "argument-hint": "[x]", **extra}
        # Act
        found = mod.check_frontmatter(fields, "demo")
        # Assert
        assert "compat-missing" in ids(found)

    @pytest.mark.parametrize("extra", [{"context": "fork", "background": "false"}, {"user-invocable": "false"}])
    def test_fork_background_passes_with_background_set_or_without_fork(self, extra):
        # Arrange
        fields = {**BASE, "compatibility": CC, **extra}
        # Act
        found = mod.check_frontmatter(fields, "demo")
        # Assert
        assert "fork-background" not in ids(found)

    def test_fork_background_warns_on_context_fork_without_background(self):
        # Arrange
        fields = {**BASE, "compatibility": CC, "context": "fork"}
        # Act
        found = only(mod.check_frontmatter(fields, "demo"), "fork-background")
        # Assert
        assert [f["level"] for f in found] == ["warning"]

    def test_agent_without_fork_passes_with_fork(self):
        # Arrange
        fields = {**BASE, "compatibility": CC, "context": "fork", "background": "false", "agent": "reviewer"}
        # Act
        found = mod.check_frontmatter(fields, "demo")
        # Assert
        assert "agent-without-fork" not in ids(found)

    def test_agent_without_fork_errors_when_context_is_absent(self):
        # Arrange
        fields = {**BASE, "compatibility": CC, "agent": "reviewer"}
        # Act
        found = mod.check_frontmatter(fields, "demo")
        # Assert
        assert "agent-without-fork" in ids(found)

    def test_does_not_flag_write_or_bash_in_allowed_tools_without_the_flag(self):
        # Arrange
        fields = {**BASE, "allowed-tools": "Read Write Bash(git status *)"}
        # Act
        found = mod.check_frontmatter(fields, "demo")
        # Assert
        assert found == []


class TestCheckBody:
    def test_passes_a_task_body_with_a_result_line_and_a_files_section(self):
        # Arrange
        body = f"# T\n\n## Files\n\n{TASK}"
        # Act
        found = mod.check_body(body, kind="task", has_bundled=True)
        # Assert
        assert found == []

    def test_accepts_an_injection_with_a_fallback_and_quoted_syntax_in_a_double_backtick_span(self):
        # Arrange
        body = "- Branch: !`git branch || echo '<none>'`\nWrite `` !`cmd` `` to inject.\n"
        # Act
        found = mod.check_body(body)
        # Assert
        assert found == []

    def test_errors_when_skill_md_reaches_500_lines(self):
        # Arrange
        body = "x\n" * 500
        # Act
        found = mod.check_body(body)
        # Assert
        assert ids(found) == ["skill-too-long"]

    def test_accepts_499_lines(self):
        # Arrange
        body = "x\n" * 499
        # Act
        found = mod.check_body(body)
        # Assert
        assert found == []

    @pytest.mark.parametrize(
        "body",
        [
            "- A: !`git status`\n```!\ngit log\n```\n",
            "````!\n```text\ngit log\n```\n````\n- A: !`git status`\n",
        ],
    )
    def test_errors_on_an_inline_injection_and_a_bang_block_without_a_fallback(self, body):
        # Arrange / Act
        found = mod.check_body(body)
        # Assert
        assert ids(found) == ["injection-fallback", "injection-fallback"]

    def test_ignores_an_inline_injection_inside_a_longer_fence_holding_a_shorter_fence(self):
        # Arrange
        body = "````text\n```\n- A: !`git status`\n```\n````\n"
        # Act
        found = mod.check_body(body)
        # Assert
        assert ids(found) == []

    def test_errors_when_bundled_files_exist_but_no_navigation_section_does(self):
        # Arrange
        body = "# T\n\n## Rules\n"
        # Act
        found = mod.check_body(body, has_bundled=True)
        # Assert
        assert ids(found) == ["navigation-missing"]

    def test_errors_when_a_task_output_has_no_result_line(self):
        # Arrange
        body = f"## Output\n\n```text\nScope: x\nNext: none\n```\n{EXAMPLE}"
        # Act
        found = mod.check_body(body, kind="task")
        # Assert
        assert ids(found) == ["output-result"]

    def test_errors_when_a_task_has_no_output_section(self):
        # Arrange / Act
        found = mod.check_body("# T\n", kind="task")
        # Assert
        assert ids(found) == ["output-missing"]

    def test_warns_spawn_builtin_when_a_body_spawns_explore_or_general_purpose(self):
        # Arrange
        bad = "Spawn one Explore agent.\nDelegate to general-purpose.\n"
        ok = "Spawn a read-only worker, never `Explore` or `general-purpose`.\nExplored 3 files.\n"
        # Act
        found = [*mod.check_body(bad, kind="task"), *mod.check_body(ok, kind="task")]
        # Assert
        assert [f["line"] for f in only(found, "spawn-builtin")] == [1, 2]

    def test_does_not_warn_spawn_builtin_for_a_lowercase_explore(self):
        # Arrange
        body = "Spawn a read-only worker to explore the module.\n"
        # Act
        found = mod.check_body(body, kind="task")
        # Assert
        assert only(found, "spawn-builtin") == []

    def test_warns_spawn_builtin_for_a_lowercase_verb_before_explore(self):
        # Arrange
        body = "Then spawn an Explore agent.\n"
        # Act
        found = mod.check_body(body, kind="task")
        # Assert
        assert [f["line"] for f in only(found, "spawn-builtin")] == [1]

    def test_warns_spawn_builtin_for_spawned_delegates_delegated_delegating(self):
        # Arrange
        body = (
            "Spawned an Explore agent.\nDelegates to general-purpose.\n"
            "Delegated to Explore.\nDelegating to general-purpose.\n"
        )
        # Act
        found = mod.check_body(body, kind="task")
        # Assert
        assert [f["line"] for f in only(found, "spawn-builtin")] == [1, 2, 3, 4]

    def test_warns_output_next_when_a_task_output_has_no_next_line(self):
        # Arrange
        body = f"## Output\n\n```text\nScope: x\nResult: done\n```\n{EXAMPLE}"
        outside = f"## Output\n\n```text\nResult: done\n```\n{EXAMPLE}\n## Notes\n\nNext: later\n"
        # Act
        found = [*mod.check_body(body, kind="task"), *mod.check_body(outside, kind="task")]
        # Assert
        assert ids(found) == ["output-next", "output-next"]

    @pytest.mark.parametrize("next_line", ["Next: none", "Next: /cdk:commit-changes | none"])
    def test_accepts_a_next_line_before_result_and_one_with_a_slash_command(self, next_line):
        # Arrange
        body = f"## Output\n\n```text\n{next_line}\nResult: done\n```\n{EXAMPLE}"
        # Act
        found = mod.check_body(body, kind="task")
        # Assert
        assert found == []

    def test_warns_output_order_when_next_precedes_open_in_the_template_and_in_the_example(self):
        # Arrange
        swapped = (
            "## Output\n\n```text\nNext: none\nOpen: none\nResult: done\n```\n\n"
            "Example:\n\n```text\nNext: none\nOpen: none\nResult: done\n```\n"
        )
        example_only = (
            "## Output\n\n```text\nOpen: none\nNext: none\nResult: done\n```\n\n"
            "Example:\n\n```text\nNext: none\nOpen: none\n```\n"
        )
        # Act
        found = [*mod.check_body(swapped, kind="task"), *mod.check_body(example_only, kind="task")]
        # Assert
        assert [(f["id"], f["rule"], f["level"]) for f in found] == [("output-order", "Q4", "warning")] * 2

    def test_does_not_warn_output_order_for_open_before_next_or_a_next_with_no_open(self):
        # Arrange
        ordered = (
            "## Output\n\n```text\nOpen: none\nNext: none\nResult: done\n```\n\n"
            "Example:\n\n```text\nOpen: none\nNext: none\nResult: done\n```\n"
        )
        no_open = f"## Output\n\n```text\nNext: none\nResult: done\n```\n{EXAMPLE}"
        # Act
        found = [*mod.check_body(ordered, kind="task"), *mod.check_body(no_open, kind="task")]
        # Assert
        assert found == []

    def test_warns_output_example_when_a_task_output_has_no_example_block(self):
        # Arrange
        body = "## Output\n\n```text\nScope: x\nNext: none\nResult: done\n```\n"
        # Act
        found = mod.check_body(body, kind="task")
        # Assert
        assert [(f["id"], f["rule"], f["level"]) for f in found] == [("output-example", "Q1", "warning")]

    def test_warns_output_example_for_an_example_label_without_a_fence_and_one_outside_output(self):
        # Arrange
        unfenced = "## Output\n\n```text\nNext: none\nResult: done\n```\n\nExample:\n\nScope: x\n"
        outside = f"## Output\n\n```text\nNext: none\nResult: done\n```\n\n## Notes\n{EXAMPLE}"
        # Act
        found = [*mod.check_body(unfenced, kind="task"), *mod.check_body(outside, kind="task")]
        # Assert
        assert ids(found) == ["output-example", "output-example"]

    def test_does_not_warn_output_example_for_an_example_line_followed_by_a_fenced_block(self):
        # Arrange
        output = "## Output\n\n```text\nNext: none\nResult: done\n```\n"
        # Act
        found = mod.check_body(f"{output}{EXAMPLE}", kind="task")
        # Assert
        assert ids(found) == []

    def test_accepts_a_qualified_example_label(self):
        # Arrange
        body = "## Output\n\n```text\nNext: none\nResult: done\n```\n\nExample (new skill):\n\n```text\nScope: x\n```\n"
        # Act
        found = mod.check_body(body, kind="task")
        # Assert
        assert ids(found) == []

    @pytest.mark.parametrize("kind", ["reference", "background-only"])
    def test_does_not_check_output_for_a_non_task_kind(self, kind):
        # Arrange
        body = "## Output\n\n```text\nNext: none\nResult: done\n```\n"
        # Act
        found = mod.check_body(body, kind=kind)
        # Assert
        assert found == []

    def test_skips_the_output_check_for_a_reference_skill(self):
        # Arrange / Act
        found = mod.check_body("# R\n", kind="reference")
        # Assert
        assert found == []


class TestCheckLayout:
    @pytest.mark.parametrize("files", [["SKILL.md", "assets/a.md", "references/r.md", "scripts/s.py"], ["SKILL.md"]])
    def test_passes_skill_md_plus_the_allowed_directories(self, files):
        # Arrange / Act
        found = mod.check_layout(files)
        # Assert
        assert found == []

    def test_errors_on_a_stray_top_level_file_and_an_unknown_directory(self):
        # Arrange
        files = ["SKILL.md", "README.md", "docs/a.md"]
        # Act
        found = mod.check_layout(files)
        # Assert
        assert [f["file"] for f in found] == ["README.md", "docs/a.md"]

    @pytest.mark.parametrize("dotfile", [".env", ".git/config"])
    def test_errors_on_a_top_level_dotfile_and_a_dot_directory(self, dotfile):
        # Arrange
        files = ["SKILL.md", dotfile]
        # Act
        found = mod.check_layout(files)
        # Assert
        assert (ids(found), found[0]["file"]) == (["dotfile"], dotfile)

    def test_errors_on_a_dotfile_nested_in_references(self):
        # Arrange
        files = ["SKILL.md", "references/.secret.md", "references/r.md"]
        # Act
        found = mod.check_layout(files)
        # Assert
        assert [f["file"] for f in found] == ["references/.secret.md"]

    def test_errors_when_skill_md_is_missing(self):
        # Arrange / Act
        found = mod.check_layout(["references/r.md"])
        # Assert
        assert ids(found) == ["skill-missing"]


class TestCheckLinks:
    def test_passes_when_every_link_resolves_and_every_file_is_linked(self):
        # Arrange
        md = "See `${CLAUDE_SKILL_DIR}/references/a.md` and ${CLAUDE_SKILL_DIR}/scripts/."
        files = ["SKILL.md", "references/a.md", "scripts/s.py"]
        # Act
        found = mod.check_links(md, files)
        # Assert
        assert found == []

    def test_skips_without_reporting_a_link_that_leaves_the_skill_directory(self):
        # Arrange
        md = "`${CLAUDE_SKILL_DIR}/../x/y.md`"
        # Act
        found = mod.check_links(md, ["SKILL.md"])
        # Assert
        assert found == []

    def test_errors_on_a_broken_link(self):
        # Arrange
        md = "`${CLAUDE_SKILL_DIR}/references/gone.md`"
        # Act
        found = mod.check_links(md, ["SKILL.md"])
        # Assert
        assert ids(found) == ["link-broken"]

    def test_errors_on_an_orphaned_bundled_file(self):
        # Arrange
        files = ["SKILL.md", "assets/lonely.md"]
        # Act
        found = mod.check_links("no links", files)
        # Assert
        assert [(f["id"], f["file"]) for f in found] == [("orphan", "assets/lonely.md")]


class TestCheckStandalone:
    @staticmethod
    def run(files):
        return mod.check_standalone(sorted(files), "/d", make_deps(files))

    @pytest.mark.parametrize(
        "content",
        [
            "`${CLAUDE_SKILL_DIR}/../other/x.md`",
            "`${CLAUDE_PLUGIN_ROOT}/skills/shared/references/y.md`",
            "`${CLAUDE_PLUGIN_ROOT}/skills/x/SKILL.md`",
        ],
    )
    def test_errors_on_a_link_into_another_skill_or_a_plugin_root_skills_path(self, content):
        # Arrange
        files = {"SKILL.md": content}
        # Act
        found = self.run(files)
        # Assert
        assert ids(found) == ["link-outside"]

    def test_passes_an_in_skill_parent_link_from_references(self):
        # Arrange
        files = {
            "SKILL.md": "x",
            "references/a.md": "See [t](../assets/x.md) and `../assets/x.md`.",
            "assets/x.md": "",
        }
        # Act
        found = self.run(files)
        # Assert
        assert found == []

    def test_passes_a_plain_skill_dir_path_and_an_in_skill_script_import(self):
        # Arrange
        files = {
            "SKILL.md": "`${CLAUDE_SKILL_DIR}/references/x.md`",
            "scripts/a.mjs": "import { b } from './b.mjs';\nimport fs from 'node:fs';",
        }
        # Act
        found = self.run(files)
        # Assert
        assert found == []

    def test_reports_the_level_file_and_line_of_a_skill_dir_parent_path(self):
        # Arrange
        files = {"SKILL.md": "`${CLAUDE_SKILL_DIR}/../shared/x.md`"}
        # Act
        found = self.run(files)
        # Assert
        assert [(f["id"], f["level"], f["file"], f["line"]) for f in found] == [
            ("link-outside", "error", "SKILL.md", 1)
        ]

    def test_errors_on_a_two_level_parent_link_in_a_reference(self):
        # Arrange
        files = {"references/a.md": "ok\n[x](../../other/x.md)"}
        # Act
        found = self.run(files)
        # Assert
        assert [(f["id"], f["line"]) for f in found] == [("link-outside", 2)]

    def test_errors_on_a_script_import_that_leaves_the_skill_root(self):
        # Arrange
        files = {"scripts/a.mjs": "import { x } from '../../../hooks/x.mjs';"}
        # Act
        found = self.run(files)
        # Assert
        assert ids(found) == ["link-outside"]


class TestCheckSkillReferences:
    @staticmethod
    def run(files, name="demo"):
        return mod.check_skill_references(sorted(files), "/d", name, make_deps(files))

    @pytest.mark.parametrize(
        "content",
        [
            "Use the Skill tool to lint.",
            "Then run /lint-code.",
            "Or `/plugin:other` runs.",
            (
                "Invoke the `cdk:commit-changes` skill (fallback: run the commit-changes skill).\n"
                "Spawn the `cdk:rubric-scorer` subagent (fallback: a subagent that scores the skill)."
            ),
            "```text\nNext: commit the changes\nNext: /demo:demo\n```",
            "````text\n```\n${CLAUDE_PLUGIN_ROOT}/x\n```\n````",
            "```text\n${CLAUDE_PLUGIN_ROOT}/x\n```\nNever use ${CLAUDE_PLUGIN_ROOT}.",
        ],
    )
    def test_allows_prose_references_own_name_and_fenced_or_never_lines(self, content):
        # Arrange
        files = {"SKILL.md": content}
        # Act
        found = self.run(files)
        # Assert
        assert found == []

    def test_errors_on_plugin_root_in_skill_md_and_a_reference(self):
        # Arrange
        files = {"SKILL.md": "Read `${CLAUDE_PLUGIN_ROOT}/x`.", "references/a.md": "See ${CLAUDE_PLUGIN_ROOT}/y."}
        # Act
        found = self.run(files)
        # Assert
        assert [f"{f['id']}:{f['file']}:{f['line']}" for f in found] == [
            "skill-reference:SKILL.md:1",
            "skill-reference:references/a.md:1",
        ]

    def test_errors_on_a_qualified_command_on_a_next_line_fenced_or_not(self):
        # Arrange
        files = {"SKILL.md": "Next: /plugin:other\n```text\n  Next: run /plugin:other\n```"}
        # Act
        found = self.run(files)
        # Assert
        assert ids(found) == ["skill-reference", "skill-reference"]


class TestCheckReferences:
    def test_passes_a_short_reference_and_a_long_one_that_opens_with_a_contents_list(self):
        # Arrange
        long = "# L\n\n## Contents\n\n" + "x\n" * 120
        deps = make_deps({"references/s.md": "# S\n", "references/l.md": long})
        # Act
        found = mod.check_references(["references/l.md", "references/s.md"], "/d", deps)
        # Assert
        assert found == []

    def test_ignores_non_reference_files(self):
        # Arrange
        deps = make_deps({"assets/t.md": "!`git status`\n"})
        # Act
        found = mod.check_references(["assets/t.md"], "/d", deps)
        # Assert
        assert found == []

    def test_errors_on_a_long_reference_without_a_contents_list(self):
        # Arrange
        deps = make_deps({"references/l.md": "# L\n" + "x\n" * 120})
        # Act
        found = mod.check_references(["references/l.md"], "/d", deps)
        # Assert
        assert ids(found) == ["contents-missing"]

    def test_errors_on_an_injection_inside_references(self):
        # Arrange
        deps = make_deps({"references/i.md": "- A: !`git status || echo '<none>'`\n"})
        # Act
        found = mod.check_references(["references/i.md"], "/d", deps)
        # Assert
        assert ids(found) == ["injection-in-reference"]


class TestCheckSkill:
    def test_returns_ok_for_a_valid_skill(self):
        # Arrange
        deps = make_deps({"SKILL.md": f"{GOOD_FM}# Demo\n"})
        # Act
        result = mod.check_skill("/x/demo", None, deps)
        # Assert
        assert result == {"ok": True, "errors": [], "warnings": []}

    def test_reports_warnings_without_failing(self):
        # Arrange
        deps = make_deps({"SKILL.md": "---\nname: demo-runner\ndescription: x\n---\n"})
        # Act
        result = mod.check_skill("/x/demo-runner", None, deps)
        # Assert
        assert (result["ok"], ids(result["warnings"])) == (True, ["name-actor"])

    def test_reports_a_malformed_frontmatter_as_f6(self):
        # Arrange
        deps = make_deps({"SKILL.md": "# no frontmatter\n"})
        # Act
        result = mod.check_skill("/x/demo", None, deps)
        # Assert
        assert (result["ok"], ids(result["errors"])) == (False, ["frontmatter-malformed"])

    def test_reports_a_missing_skill_md(self):
        # Arrange
        deps = make_deps({"references/a.md": "# A\n"})
        # Act
        result = mod.check_skill("/x/demo", None, deps)
        # Assert
        assert "skill-missing" in ids(result["errors"])

    def test_rethrows_an_unexpected_read_error(self):
        # Arrange
        def read(_path):
            raise PermissionError("denied")

        deps = make_deps({"SKILL.md": GOOD_FM}, read=read)
        # Act / Assert
        with pytest.raises(PermissionError, match="denied"):
            mod.check_skill("/x/demo", None, deps)


class TestParseArgs:
    def test_parses_a_directory_and_a_kind(self):
        # Arrange / Act
        args = mod.parse_args(["skills/x", "--kind", "task"])
        # Assert
        assert (args.dir, args.kind) == ("skills/x", "task")

    def test_parses_a_directory_alone(self):
        # Arrange / Act
        args = mod.parse_args(["skills/x"])
        # Assert
        assert (args.dir, args.kind) == ("skills/x", None)

    @pytest.mark.parametrize(
        "argv",
        [[], ["x", "--kind", "weird"], ["x", "--kind"], ["skills/x", "--allow", "skills/shared/"], ["a", "b"]],
    )
    def test_rejects_no_directory_an_unknown_kind_and_extra_arguments(self, argv):
        # Arrange / Act
        args = mod.parse_args(argv)
        # Assert
        assert args is None


class TestMain:
    def test_prints_json_and_returns_0_for_a_valid_skill(self):
        # Arrange
        deps = make_deps({"SKILL.md": f"{GOOD_FM}# Demo\n"})
        # Act
        code = mod.main(["/x/demo"], deps)
        # Assert
        assert (code, json.loads(deps.out["logs"][0])["ok"]) == (0, True)

    def test_returns_1_when_errors_are_found(self):
        # Arrange
        deps = make_deps({"SKILL.md": "---\nname: other\ndescription: x\n---\n"})
        # Act
        code = mod.main(["/x/demo"], deps)
        # Assert
        assert (code, json.loads(deps.out["logs"][0])["errors"][0]["id"]) == (1, "name-dir")

    def test_returns_2_with_a_usage_line_on_bad_arguments(self):
        # Arrange
        deps = make_deps({})
        # Act
        code = mod.main([], deps)
        # Assert
        assert code == 2
        assert "usage" in deps.out["errors"][0]

    def test_returns_2_when_the_directory_does_not_exist(self):
        # Arrange
        def gone(_d):
            raise FileNotFoundError("nope")

        deps = make_deps({}, list=gone)
        # Act
        code = mod.main(["/x/missing"], deps)
        # Assert
        assert (code, deps.out["errors"]) == (2, ["validate-skill: /x/missing not found"])

    def test_rethrows_other_errors(self):
        # Arrange
        def broken(_d):
            raise RuntimeError("boom")

        deps = make_deps({}, list=broken)
        # Act / Assert
        with pytest.raises(RuntimeError, match="boom"):
            mod.main(["/x/y"], deps)


class TestCheckSelfContained:
    @staticmethod
    def run(files):
        return mod.check_self_contained(sorted(files), "/d", make_deps(files))

    def test_reserved_folder_passes_normal_folders(self):
        # Arrange
        files = {"SKILL.md": "x", "references/a.md": "x"}
        # Act
        found = self.run(files)
        # Assert
        assert found == []

    def test_reserved_folder_errors_on_synced_and_anthropic_skills(self):
        # Arrange
        files = {"SKILL.md": "x", "references/synced/a.md": "x", "assets/anthropic-skills/b.md": "x"}
        # Act
        found = self.run(files)
        # Assert
        assert ids(found) == ["reserved-folder", "reserved-folder"]

    def test_reserved_folder_matches_any_capitalization(self):
        # Arrange
        files = {"SKILL.md": "x", "references/Synced/a.md": "x", "assets/SYNCED/b.md": "x"}
        # Act
        found = self.run(files)
        # Assert
        assert ids(found) == ["reserved-folder", "reserved-folder"]

    def test_reserved_folder_ignores_near_misses(self):
        # Arrange
        files = {"SKILL.md": "x", "references/syncing/a.md": "x"}
        # Act
        found = self.run(files)
        # Assert
        assert found == []

    def test_path_parent_passes_a_skill_dir_link(self):
        # Arrange
        files = {"SKILL.md": "See `${CLAUDE_SKILL_DIR}/references/a.md`."}
        # Act
        found = self.run(files)
        # Assert
        assert found == []

    def test_path_parent_errors_on_a_bare_parent_path(self):
        # Arrange
        files = {"SKILL.md": "See [x](../other/a.md)."}
        # Act
        found = self.run(files)
        # Assert
        assert ids(found) == ["path-parent"]

    def test_path_absolute_allows_claude_scope_paths(self):
        # Arrange
        files = {"SKILL.md": "User scope is ~/.claude/skills/x/."}
        # Act
        found = self.run(files)
        # Assert
        assert found == []

    def test_path_absolute_errors_on_users_home_tilde_and_drive_paths(self):
        # Arrange
        files = {"SKILL.md": "a /Users/me/x\nb `/home/me/y`\nc ~/notes\nd C:\\dir"}
        # Act
        found = self.run(files)
        # Assert
        assert len(only(found, "path-absolute")) == 4

    def test_path_backslash_passes_forward_slashes(self):
        # Arrange
        files = {"SKILL.md": "Read references/x.md"}
        # Act
        found = self.run(files)
        # Assert
        assert found == []

    def test_path_backslash_errors_on_a_backslash_path(self):
        # Arrange
        files = {"SKILL.md": "Read references\\x.md"}
        # Act
        found = self.run(files)
        # Assert
        assert ids(found) == ["path-backslash"]

    def test_nested_reference_passes_a_reference_that_links_nothing_or_an_unbundled_name(self):
        # Arrange
        files = {"SKILL.md": "x", "references/a.md": "See notes.md and README.md.", "references/b.md": "x"}
        # Act
        found = self.run(files)
        # Assert
        assert found == []

    def test_nested_reference_errors_on_a_path_a_skill_dir_path_and_a_markdown_link(self):
        # Arrange
        files = {
            "SKILL.md": "x",
            "references/a.md": "See references/b.md.\nSee `${CLAUDE_SKILL_DIR}/references/b.md`.\nSee [b](b.md).",
            "references/b.md": "x",
        }
        # Act
        found = self.run(files)
        # Assert
        assert ids(found) == ["nested-reference"] * 3

    def test_nested_reference_lets_skill_md_link_references(self):
        # Arrange
        files = {"SKILL.md": "See `${CLAUDE_SKILL_DIR}/references/b.md`.", "references/b.md": "x"}
        # Act
        found = self.run(files)
        # Assert
        assert found == []

    def test_time_sensitive_passes_timeless_text(self):
        # Arrange
        files = {"SKILL.md": "Use the latest stable release."}
        # Act
        found = self.run(files)
        # Assert
        assert found == []

    def test_time_sensitive_warns_on_currently_and_dated_phrases(self):
        # Arrange
        files = {"SKILL.md": "This is currently beta.\nAs of March the API changed.\nSupported until 2027."}
        # Act
        found = self.run(files)
        # Assert
        assert [(f["id"], f["level"]) for f in found] == [("time-sensitive", "warning")] * 3

    @pytest.mark.parametrize(
        "content",
        ["The snapshot was taken 2026-10-24 on this machine.", "- Released 2025-01-31 with breaking changes."],
    )
    def test_time_sensitive_warns_on_an_iso_date_in_prose_or_a_bullet(self, content):
        # Arrange
        files = {"SKILL.md": content}
        # Act
        found = self.run(files)
        # Assert
        assert [(f["id"], f["rule"], f["level"]) for f in found] == [("time-sensitive", "B11", "warning")]

    @pytest.mark.parametrize(
        "content",
        [
            "Fetched: 2026-10-24 (local version 2.1.310)",
            "```text\n## [1.0.0] - 2026-10-24\n```",
            "````markdown\n```\nReleased 2026-10-24.\n```\n````",
            "````text\n```\nReleased 2026-10-24.\n````",
        ],
    )
    def test_time_sensitive_passes_an_iso_date_on_a_fetched_line_or_inside_a_fence(self, content):
        # Arrange
        files = {"SKILL.md": content}
        # Act
        found = self.run(files)
        # Assert
        assert found == []

    def test_time_sensitive_warns_on_an_iso_date_after_a_fence_that_closed(self):
        # Arrange
        files = {"SKILL.md": "````markdown\nx\n````\nReleased 2026-10-24."}
        # Act
        found = self.run(files)
        # Assert
        assert [(f["id"], f["line"]) for f in found] == [("time-sensitive", 4)]
