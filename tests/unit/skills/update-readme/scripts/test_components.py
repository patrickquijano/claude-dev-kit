import json

import pytest
from support import load_script

mod = load_script("skills/update-readme/scripts/components.py")


def stub(files, dirs=None):
    """Stub fs: `files` maps path to text, `dirs` maps path to `(name, is_dir)` entries."""
    dirs = dirs or {}
    out, err = [], []
    deps = mod.Deps(
        read_file=lambda path: files[path],
        list_dir=lambda path: dirs.get(path, []),
        exists=lambda path: path in files,
        log=out.append,
        error=err.append,
    )
    return deps, out, err


class TestIsSafePath:
    @pytest.mark.parametrize("path", ["/a/b", "/x/my-plugin_1", "/My Projects/app", "/é/x", "C:/dir", "z:/My Apps/é"])
    def test_accepts_an_absolute_safe_path(self, path):
        # Arrange / Act
        result = mod.is_safe_path(path)
        # Assert
        assert result is True

    @pytest.mark.parametrize("path", ["a", "/a/../b", "/a\nb", "/a\u0000b"])
    def test_rejects_relative_dotdot_and_control_character_paths(self, path):
        # Arrange / Act
        result = mod.is_safe_path(path)
        # Assert
        assert result is False

    @pytest.mark.parametrize(
        "path", ["C:dir", "C:", "C:\\dir", "C:/a/../b", "C:/a\\..\\b", "C:/a\nb", "1:/dir", "é:/dir", "CC:/dir"]
    )
    def test_rejects_an_unsafe_or_relative_drive_path(self, path):
        # Arrange / Act
        result = mod.is_safe_path(path)
        # Assert
        assert result is False


class TestFrontmatterField:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("---\nname: x\ndescription: Does it. Use now.\n---\nbody", "Does it. Use now."),
            ('---\ndescription: "A: b"\n---\n', "A: b"),
        ],
    )
    def test_reads_a_plain_and_a_quoted_value(self, text, expected):
        # Arrange / Act
        value = mod.frontmatter_field(text, "description")
        # Assert
        assert value == expected

    def test_joins_a_block_scalar(self):
        # Arrange
        text = "---\ndescription: >\n  one\n  two\nname: x\n---\n"
        # Act
        value = mod.frontmatter_field(text, "description")
        # Assert
        assert value == "one two"

    @pytest.mark.parametrize("text", ["---\nname: x\n---\n", "no front", None])
    def test_returns_empty_for_a_missing_key_or_no_frontmatter(self, text):
        # Arrange / Act
        value = mod.frontmatter_field(text, "description")
        # Assert
        assert value == ""

    def test_ignores_a_key_that_appears_only_in_the_body(self):
        # Arrange
        text = "---\nname: x\n---\ndescription: body\n"
        # Act
        value = mod.frontmatter_field(text, "description")
        # Assert
        assert value == ""


class TestHookLines:
    def test_lists_each_event_with_its_script_and_matcher_including_exec_form_args(self):
        # Arrange
        text = json.dumps(
            {
                "hooks": {
                    "Stop": [{"hooks": [{"command": 'node "${CLAUDE_PLUGIN_ROOT}/hooks/scripts/stop.mjs"'}]}],
                    "SubagentStop": [
                        {"matcher": "m", "hooks": [{"command": "node", "args": ["/p/subagent-stop.mjs"]}]}
                    ],
                }
            }
        )
        # Act
        lines = mod.hook_lines(text)
        # Assert
        assert lines == [
            "Stop — hooks/hooks.json — runs stop.mjs",
            "SubagentStop — hooks/hooks.json — runs subagent-stop.mjs (matcher m)",
        ]

    def test_names_a_python_hook_script(self):
        # Arrange
        text = json.dumps({"hooks": {"Stop": [{"hooks": [{"command": "run-python.sh", "args": ["/p/stop.py"]}]}]}})
        # Act
        lines = mod.hook_lines(text)
        # Assert
        assert lines == ["Stop — hooks/hooks.json — runs stop.py"]

    def test_reports_an_event_with_no_command(self):
        # Arrange
        text = '{"hooks":{"Stop":[]}}'
        # Act
        lines = mod.hook_lines(text)
        # Assert
        assert lines == ["Stop — hooks/hooks.json — runs no command"]

    def test_throws_on_invalid_json(self):
        # Arrange
        text = "{"
        # Act / Assert
        with pytest.raises(json.JSONDecodeError):
            mod.hook_lines(text)

    @pytest.mark.parametrize("text", ["{}", "[]"])
    def test_throws_when_there_is_no_hooks_object(self, text):
        # Arrange / Act / Assert
        with pytest.raises(ValueError, match="no hooks object"):
            mod.hook_lines(text)


PLUGIN = {
    "/r/.claude-plugin/plugin.json": "{}",
    "/r/skills/b/SKILL.md": "---\nname: b\ndescription: Bee.\n---\n",
    "/r/skills/a/SKILL.md": "---\nname: a\ndescription: Ay.\n---\n",
    "/r/agents/z.md": "---\nname: z\ndescription: Zed.\n---\n",
}
DIRS = {
    "/r/skills": [("b", True), ("a", True), ("stray.md", False)],
    "/r/agents": [("z.md", False), ("notes.txt", False)],
}


class TestCollect:
    def test_lists_every_skill_and_agent_sorted_with_counts_and_no_hooks_file(self):
        # Arrange
        deps, _out, _err = stub(PLUGIN, DIRS)
        # Act
        text = mod.collect("/r", deps)
        # Assert
        assert text == "\n".join(
            [
                "Skills (2):",
                "a — skills/a/SKILL.md — Ay.",
                "b — skills/b/SKILL.md — Bee.",
                "Agents (1):",
                "z — agents/z.md — Zed.",
                "Hooks (0):",
                "",
            ]
        )

    def test_lists_the_hooks_section_from_hooks_json(self):
        # Arrange
        hooks = json.dumps(
            {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "node", "args": ["/h/stop.mjs"]}]}]}}
        )
        deps, _out, _err = stub({**PLUGIN, "/r/hooks/hooks.json": hooks}, DIRS)
        # Act
        text = mod.collect("/r", deps)
        # Assert
        assert text.endswith("\nHooks (1):\nStop — hooks/hooks.json — runs stop.mjs")

    def test_says_no_description_for_a_skill_without_a_description_field(self):
        # Arrange
        files = {"/r/.claude-plugin/plugin.json": "{}", "/r/skills/q/SKILL.md": "---\nname: q\n---\n"}
        deps, _out, _err = stub(files, {"/r/skills": [("q", True)]})
        # Act
        text = mod.collect("/r", deps)
        # Assert
        assert "q — skills/q/SKILL.md — no description" in text

    def test_does_not_cap_a_long_list(self):
        # Arrange
        files = {"/r/.claude-plugin/plugin.json": "{}"}
        entries = []
        for i in range(60):
            entries.append((f"s{i}", True))
            files[f"/r/skills/s{i}/SKILL.md"] = f"---\ndescription: d{i}\n---\n"
        deps, _out, _err = stub(files, {"/r/skills": entries})
        # Act
        text = mod.collect("/r", deps)
        # Assert
        assert [text.startswith("Skills (60):"), "s59 — skills/s59/SKILL.md — d59" in text] == [True, True]

    def test_returns_none_when_the_root_is_not_a_plugin(self):
        # Arrange
        deps, _out, _err = stub({})
        # Act
        text = mod.collect("/r", deps)
        # Assert
        assert text is None

    def test_skips_a_skill_directory_without_skill_md(self):
        # Arrange
        deps, _out, _err = stub({"/r/.claude-plugin/plugin.json": "{}"}, {"/r/skills": [("empty", True)]})
        # Act
        text = mod.collect("/r", deps)
        # Assert
        assert text.startswith("Skills (0):")


class Stream:
    """Stub text stream that records `reconfigure` calls and writes."""

    def __init__(self):
        self.encodings, self.written = [], []

    def reconfigure(self, encoding):
        self.encodings.append(encoding)

    def write(self, text):
        self.written.append(text)

    def flush(self):
        pass


def stub_streams(monkeypatch, main):
    out, err = Stream(), Stream()
    monkeypatch.setattr(mod.sys, "stdout", out)
    monkeypatch.setattr(mod.sys, "stderr", err)
    monkeypatch.setattr(mod, "main", main)
    return out, err


class TestEntry:
    @pytest.mark.parametrize("code", [0, 2])
    def test_reconfigures_the_streams_to_utf_8_before_main(self, monkeypatch, code):
        # Arrange
        seen = []

        def main(_argv):
            seen.extend([*out.encodings, *err.encodings])
            return code

        out, err = stub_streams(monkeypatch, main)
        # Act
        result = mod.entry()
        # Assert
        assert [result, seen] == [code, ["utf-8", "utf-8"]]

    @pytest.mark.parametrize(
        ("error", "line"), [(OSError("é gone"), "components: é gone"), (KeyError(), "components: KeyError")]
    )
    def test_prints_one_stderr_line_and_returns_1_on_an_unexpected_error(self, monkeypatch, error, line):
        # Arrange
        def main(_argv):
            raise error

        _out, err = stub_streams(monkeypatch, main)
        # Act
        result = mod.entry()
        # Assert
        assert [result, "".join(err.written), err.encodings] == [1, f"{line}\n", ["utf-8"]]


class TestMain:
    def test_prints_the_report_and_returns_0_for_a_plugin_root(self):
        # Arrange
        deps, out, _err = stub({"/r/.claude-plugin/plugin.json": "{}"})
        # Act
        code = mod.main(["/r/"], deps)
        # Assert
        assert [code, out[0].startswith("Skills (0):")] == [0, True]

    def test_prints_the_not_a_plugin_line_for_a_non_plugin_root(self):
        # Arrange
        deps, out, _err = stub({})
        # Act
        code = mod.main(["/r"], deps)
        # Assert
        assert [code, out] == [0, ["Components: none (not a plugin)"]]

    def test_reads_a_plugin_under_a_windows_drive_root(self):
        # Arrange
        deps, out, _err = stub({"C:/r/.claude-plugin/plugin.json": "{}"})
        # Act
        code = mod.main(["C:/r/"], deps)
        # Assert
        assert [code, out[0].startswith("Skills (0):")] == [0, True]

    @pytest.mark.parametrize("argv", [[], ["rel"], ["C:rel"], ["/a", "/b"]])
    def test_returns_2_for_a_missing_or_unsafe_argument(self, argv):
        # Arrange
        deps, _out, err = stub({})
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert [code, len(err)] == [2, 1]
