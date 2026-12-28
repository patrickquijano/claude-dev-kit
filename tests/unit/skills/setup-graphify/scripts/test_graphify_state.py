import json
import os
from pathlib import Path

import pytest
from support import load_script

mod = load_script("skills/setup-graphify/scripts/graphify_state.py")

ROOT = str(Path("/repo"))
HOME = str(Path("/home/u"))
ASSET = str(Path("/asset/graphify-rules.md"))
BLOCK = "graphify-out/*\n!graphify-out/graph.json\n!graphify-out/GRAPH_REPORT.md\n"


def at(*p):
    return str(Path(ROOT, *p))


class FsStub:
    def __init__(self, files=None):
        self.store = dict(files or {})
        self.writes = []
        self.logs = []
        self.errors = []

    def write(self, path, text):
        self.writes.append((path, text))
        self.store[path] = text

    def listdir(self, directory):
        return [os.path.basename(p) for p in self.store if os.path.dirname(p) == directory]

    def deps(self):
        return mod.Deps(
            exists=self.store.__contains__,
            read=self.store.__getitem__,
            write=self.write,
            listdir=self.listdir,
            home=HOME,
            log=self.logs.append,
            error=self.errors.append,
            asset_path=ASSET,
        )


GRAPH = {
    at("graphify-out", "GRAPH_REPORT.md"): "# r\n",
    at("graphify-out", "graph.json"): "{}",
}


class TestReadState:
    def test_reports_a_fully_set_up_repo(self):
        # Arrange
        fs = FsStub(
            {
                **GRAPH,
                at(".claude", "skills", "graphify", ".graphify_version"): "1",
                at(".claude", "settings.json"): '{"hooks":"graphify hook-guard"}',
                at(".claude", "rules", "graphify.md"): "rules",
                ASSET: "rules",
                at("CLAUDE.md"): "# x\n## graphify\n",
                at(".gitignore"): BLOCK,
            }
        )
        # Act
        state = mod.read_state(ROOT, fs.deps())
        # Assert
        assert (
            state["skill"],
            state["claudeHooks"],
            state["graph"]["present"],
            state["rules"],
            state["claudeMdSection"],
            state["gitignore"]["missing"],
        ) == ("project", True, True, "identical", True, [])

    @pytest.mark.parametrize(
        "parts", [("CLAUDE.md",), (".claude", "CLAUDE.md"), ("AGENTS.md",), (".claude", "AGENTS.md")]
    )
    def test_finds_the_graphify_section_in_any_instruction_file(self, parts):
        # Arrange
        fs = FsStub({at("CLAUDE.md"): "# x\n", at(*parts): "# x\n## graphify\n"})
        # Act
        state = mod.read_state(ROOT, fs.deps())
        # Assert
        assert state["claudeMdSection"] is True

    @pytest.mark.parametrize("parts", [("README.md",), ("docs", "CLAUDE.md")])
    def test_ignores_a_graphify_section_in_another_file(self, parts):
        # Arrange
        fs = FsStub({at(*parts): "## graphify\n"})
        # Act
        state = mod.read_state(ROOT, fs.deps())
        # Assert
        assert state["claudeMdSection"] is False

    def test_counts_placeholder_community_names_and_finds_a_user_level_skill(self):
        # Arrange
        report = '### Community 1 - "Community 1"\n### Community 2 - "Auth"\n### Community 3 - "Community 3"\n'
        fs = FsStub(
            {
                **GRAPH,
                at("graphify-out", "GRAPH_REPORT.md"): report,
                str(Path(HOME, ".claude", "skills", "graphify", ".graphify_version")): "1",
            }
        )
        # Act
        state = mod.read_state(ROOT, fs.deps())
        # Assert
        assert (state["placeholders"], state["skill"]) == (2, "user")

    def test_reports_an_empty_repo_as_nothing_done(self):
        # Arrange
        fs = FsStub()
        # Act
        state = mod.read_state(ROOT, fs.deps())
        # Assert
        assert (
            state["skill"],
            state["claudeHooks"],
            state["graph"]["missing"],
            state["rules"],
            state["gitignore"]["exists"],
        ) == ("none", False, ["GRAPH_REPORT.md", "graph.json"], "absent", False)

    def test_flags_a_differing_rules_file_and_a_blocking_line_and_skips_eslintignore_with_a_flat_config(self):
        # Arrange
        fs = FsStub(
            {
                at(".claude", "rules", "graphify.md"): "mine",
                ASSET: "plugin",
                at(".gitignore"): "node_modules\n/graphify-out\n",
                at(".eslintignore"): "dist\n",
                at("eslint.config.mjs"): "",
            }
        )
        # Act
        state = mod.read_state(ROOT, fs.deps())
        # Assert
        assert (state["rules"], state["gitignore"]["conflict"], state["ignoreFiles"]) == (
            "differs",
            "/graphify-out",
            [],
        )

    def test_reports_each_present_ignore_file_with_whether_it_lacks_the_entry(self):
        # Arrange
        fs = FsStub({at(".prettierignore"): "dist\n", at(".dockerignore"): "graphify-out/\n"})
        # Act
        state = mod.read_state(ROOT, fs.deps())
        # Assert
        assert state["ignoreFiles"] == [
            {"file": ".prettierignore", "missing": True},
            {"file": ".dockerignore", "missing": False},
        ]

    @pytest.mark.parametrize("root", ["repo", ".", "", None])
    def test_rejects_a_relative_or_missing_root(self, root):
        # Arrange
        fs = FsStub()
        # Act
        state = mod.read_state(root, fs.deps())
        # Assert
        assert state == {"ok": False, "error": "root must be an absolute path"}


class TestApplyAppends:
    def test_appends_only_the_missing_gitignore_lines_and_the_missing_ignore_entries(self):
        # Arrange
        fs = FsStub(
            {
                at(".gitignore"): "node_modules\ngraphify-out/*",
                at(".prettierignore"): "dist\n",
                at(".dockerignore"): "graphify-out/\n",
            }
        )
        # Act
        result = mod.apply_appends(ROOT, False, fs.deps())
        # Assert
        assert (
            fs.store[at(".gitignore")],
            fs.store[at(".prettierignore")],
            [c["file"] for c in result["changes"]],
        ) == (
            "node_modules\ngraphify-out/*\n!graphify-out/graph.json\n!graphify-out/GRAPH_REPORT.md\n",
            "dist\ngraphify-out/\n",
            [".gitignore", ".prettierignore"],
        )

    @pytest.mark.parametrize(
        "before",
        [
            "!graphify-out/graph.json\n",
            "!graphify-out/graph.json\n!graphify-out/GRAPH_REPORT.md\ngraphify-out/*\n",
        ],
    )
    def test_leaves_the_negations_after_the_glob_and_a_second_append_changes_nothing(self, before):
        # Arrange
        fs = FsStub({at(".gitignore"): before})
        mod.apply_appends(ROOT, False, fs.deps())
        first = fs.store[at(".gitignore")]
        # Act
        result = mod.apply_appends(ROOT, False, fs.deps())
        # Assert
        lines = first.split("\n")
        last_glob = len(lines) - 1 - lines[::-1].index("graphify-out/*")
        assert (
            first.startswith(before),
            {"!graphify-out/graph.json", "!graphify-out/GRAPH_REPORT.md"} <= set(lines[last_glob + 1 :]),
            fs.store[at(".gitignore")] == first,
            result["changes"],
        ) == (True, True, True, [])

    def test_creates_the_gitignore_when_asked(self):
        # Arrange
        fs = FsStub()
        # Act
        result = mod.apply_appends(ROOT, True, fs.deps())
        # Assert
        assert (fs.store[at(".gitignore")], len(result["changes"])) == (BLOCK, 1)

    def test_skips_a_missing_gitignore_without_the_flag(self):
        # Arrange
        fs = FsStub()
        # Act
        result = mod.apply_appends(ROOT, False, fs.deps())
        # Assert
        assert (result["skipped"], fs.writes) == ([{"file": ".gitignore", "reason": "absent"}], [])

    def test_leaves_a_gitignore_with_a_blocking_line_untouched(self):
        # Arrange
        fs = FsStub({at(".gitignore"): "graphify-out/\n"})
        # Act
        result = mod.apply_appends(ROOT, True, fs.deps())
        # Assert
        assert (fs.writes, result["skipped"]) == ([], [{"file": ".gitignore", "reason": "existing line graphify-out/"}])

    def test_writes_nothing_when_every_entry_is_present(self):
        # Arrange
        fs = FsStub({at(".gitignore"): BLOCK, at(".prettierignore"): "graphify-out/\n"})
        # Act
        result = mod.apply_appends(ROOT, False, fs.deps())
        # Assert
        assert (fs.writes, result) == ([], {"ok": True, "changes": [], "skipped": []})

    @pytest.mark.parametrize("root", [".", "repo", None])
    def test_rejects_a_relative_root(self, root):
        # Arrange
        fs = FsStub()
        # Act
        result = mod.apply_appends(root, False, fs.deps())
        # Assert
        assert result["ok"] is False


class TestLineSet:
    def test_splits_on_lf_and_crlf_and_trims(self):
        # Arrange / Act
        result = mod.line_set(" a \r\nb\n")
        # Assert
        assert result == ["a", "b", ""]

    def test_returns_one_empty_line_for_empty_text(self):
        # Arrange / Act
        result = mod.line_set("")
        # Assert
        assert result == [""]


class TestMissingLines:
    def test_returns_the_wanted_lines_the_text_lacks_in_order(self):
        # Arrange / Act
        result = mod.missing_lines("b\n", ["a", "b", "c"])
        # Assert
        assert result == ["a", "c"]

    def test_returns_nothing_when_all_are_present(self):
        # Arrange / Act
        result = mod.missing_lines("a\r\nb", ["a", "b"])
        # Assert
        assert result == []


class TestGitignoreMissing:
    BLOCK = ("graphify-out/*", "!graphify-out/graph.json", "!graphify-out/GRAPH_REPORT.md")

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            pytest.param("", list(BLOCK), id="empty"),
            pytest.param("!graphify-out/graph.json\n", list(BLOCK), id="negation-without-glob"),
            pytest.param("graphify-out/*\n!graphify-out/graph.json\n", list(BLOCK[2:]), id="one-negation-lacking"),
        ],
    )
    def test_returns_the_lines_to_append(self, text, expected):
        # Arrange / Act
        result = mod.gitignore_missing(text)
        # Assert
        assert result == expected

    @pytest.mark.parametrize(
        "text",
        [
            pytest.param("\n".join(BLOCK), id="ordered-block"),
            pytest.param("\r\n".join(["node_modules/", *BLOCK, "dist/"]), id="crlf-with-other-lines"),
        ],
    )
    def test_returns_nothing_for_a_complete_ordered_block(self, text):
        # Arrange / Act
        result = mod.gitignore_missing(text)
        # Assert
        assert result == []


class TestMain:
    def test_prints_the_state_as_compact_json_with_exit_0(self):
        # Arrange
        fs = FsStub()
        # Act
        code = mod.main(["state", "--root", ROOT], fs.deps())
        # Assert
        assert (code, json.loads(fs.logs[0])["skill"], fs.writes, fs.logs[0].startswith('{"ok":true,')) == (
            0,
            "none",
            [],
            True,
        )

    def test_append_writes_and_prints_the_changes_with_exit_0(self):
        # Arrange
        fs = FsStub()
        # Act
        code = mod.main(["append", "--root", ROOT, "--create-gitignore"], fs.deps())
        # Assert
        assert (code, json.loads(fs.logs[0])["changes"][0]["file"], len(fs.writes)) == (0, ".gitignore", 1)

    @pytest.mark.parametrize("argv", [["state"], ["bogus", "--root", ROOT], [], ["state", "--root"]])
    def test_exits_2_with_usage_on_a_missing_root_or_unknown_command(self, argv):
        # Arrange
        fs = FsStub()
        # Act
        code = mod.main(argv, fs.deps())
        # Assert
        assert (code, fs.errors, fs.logs) == (2, [mod.USAGE], [])

    def test_exits_2_when_create_gitignore_is_passed_to_state(self):
        # Arrange
        fs = FsStub()
        # Act
        code = mod.main(["state", "--root", ROOT, "--create-gitignore"], fs.deps())
        # Assert
        assert (code, fs.errors[0].startswith("usage:")) == (2, True)

    def test_exits_1_on_a_relative_root(self):
        # Arrange
        fs = FsStub()
        # Act
        code = mod.main(["state", "--root", "repo"], fs.deps())
        # Assert
        assert code == 1
