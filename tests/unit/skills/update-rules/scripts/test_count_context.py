import os
from types import SimpleNamespace

import pytest
from support import load_script

mod = load_script("skills/update-rules/scripts/count_context.py")

ROOT = os.path.abspath("/stub/proj")


def at(*parts):
    return os.path.join(ROOT, *parts)


def fs_stub(files, **over):
    """Stub Deps over a `{absolute path: text}` map; directories are implied by their children."""
    dirs = set()
    for f in files:
        d = os.path.dirname(f)
        while d not in dirs:
            dirs.add(d)
            d = os.path.dirname(d)
    logs, errors = [], []
    fields = {
        "exists": lambda p: p in files or p in dirs,
        "read_file": lambda p: files[p],
        "list_rules": lambda d: [os.path.relpath(f, d) for f in files if f.startswith(d + os.sep)],
        "tracked_files": lambda root: [],
        "walk_files": lambda root: ([], False),
        "matches_glob": lambda file, glob: file.endswith(glob.replace("**/*", "")),
        "log": logs.append,
        "error": errors.append,
    }
    deps = mod.Deps(**{**fields, **over})
    deps.logs, deps.errors = logs, errors
    return deps


class TestCountNonBlank:
    @pytest.mark.parametrize(("text", "expected"), [("a\n\n  \nb\r\nc\n", 3), ("only", 1)])
    def test_counts_only_non_blank_lines(self, text, expected):
        # Arrange / Act
        result = mod.count_non_blank(text)
        # Assert
        assert result == expected

    @pytest.mark.parametrize("text", ["", "\n \n\t\n", None])
    def test_returns_0_for_empty_whitespace_only_and_missing_text(self, text):
        # Arrange / Act
        result = mod.count_non_blank(text)
        # Assert
        assert result == 0


class TestParsePaths:
    def test_reads_a_block_list_and_strips_quotes(self):
        # Arrange
        text = "---\npaths:\n  - '**/*.mjs'\n  - \"tests/**\"\n---\nbody"
        # Act
        result = mod.parse_paths(text)
        # Assert
        assert result == ["**/*.mjs", "tests/**"]

    def test_reads_an_inline_list_and_keeps_commas_inside_braces(self):
        # Arrange
        text = "---\npaths: [src/**/*.{ts,tsx}, docs/**]\n---\n"
        # Act
        result = mod.parse_paths(text)
        # Assert
        assert result == ["src/**/*.{ts,tsx}", "docs/**"]

    @pytest.mark.parametrize("text", ["# Title\npaths:\n  - a\n", "---\ndescription: x\n---\n- item\n", None])
    def test_returns_an_empty_list_without_frontmatter_or_a_paths_key(self, text):
        # Arrange / Act
        result = mod.parse_paths(text)
        # Assert
        assert result == []


class TestFindImports:
    def test_finds_relative_imports_at_line_start_and_after_a_space(self):
        # Arrange
        text = "@docs/a.md\nSee @b.md for more."
        # Act
        result = mod.find_imports(text)
        # Assert
        assert result == ["docs/a.md", "b.md"]

    def test_strips_trailing_punctuation(self):
        # Arrange
        text = "Read @a.md, then @b.md."
        # Act
        result = mod.find_imports(text)
        # Assert
        assert result == ["a.md", "b.md"]

    def test_ignores_code_fences_code_spans_home_and_absolute_paths_and_emails(self):
        # Arrange
        text = "```\n@fenced.md\n```\n`@span.md` @~/home.md @/abs.md me@mail.com"
        # Act
        result = mod.find_imports(text)
        # Assert
        assert result == []

    def test_returns_an_empty_list_for_text_without_imports(self):
        # Arrange
        text = "plain text"
        # Act
        result = mod.find_imports(text)
        # Assert
        assert result == []


class TestMatchesGlob:
    @pytest.mark.parametrize(
        ("file", "glob"),
        [
            ("a.mjs", "**/*.mjs"),
            ("x/y/b.mjs", "**/*.mjs"),
            ("src/a/b.tsx", "src/**/*.{ts,tsx}"),
            ("src/c.ts", "src/**/*.{ts,tsx}"),
        ],
    )
    def test_matches_double_star_across_directories_and_braces(self, file, glob):
        # Arrange / Act
        result = mod.matches_glob(file, glob)
        # Assert
        assert result is True

    @pytest.mark.parametrize(
        ("file", "glob"),
        [("a/b.mjs", "*.mjs"), ("a.md", "**/*.mjs"), ("axjson", ".a?json"), ("a.ts", "a.{ts")],
    )
    def test_does_not_let_a_star_cross_a_directory_and_treats_metacharacters_literally(self, file, glob):
        # Arrange / Act
        result = mod.matches_glob(file, glob)
        # Assert
        assert result is False


class TestCountContext:
    def test_counts_project_files_unscoped_rules_and_imports_and_reports_glob_matches(self):
        # Arrange
        files = {
            at("CLAUDE.md"): "one\n\ntwo\n@extra.md\n",
            at("extra.md"): "x\ny\n",
            at(".claude", "rules", "always.md"): "a\nb\nc\n",
            at(".claude", "rules", "scoped.md"): '---\npaths:\n  - "**/*.mjs"\n---\nbody\n',
        }
        deps = fs_stub(files, tracked_files=lambda root: ["a.mjs", "b/c.mjs", "d.md"])
        # Act
        result = mod.count_context(ROOT, deps)
        # Assert
        assert [result["project"], result["rules"], result["alwaysLoaded"]] == [
            [
                {"path": "CLAUDE.md", "lines": 3},
                {"path": ".claude/rules/always.md", "lines": 3},
                {"path": "extra.md", "lines": 2},
            ],
            [{"file": ".claude/rules/scoped.md", "globs": [{"glob": "**/*.mjs", "matches": 2}]}],
            "8 + 0",
        ]

    def test_counts_an_ancestor_claude_md_separately(self):
        # Arrange
        parent = os.path.abspath("/stub/CLAUDE.md")
        deps = fs_stub({at("CLAUDE.md"): "a\n", parent: "p\nq\n"})
        # Act
        result = mod.count_context(ROOT, deps)
        # Assert
        assert [result["ancestors"], result["alwaysLoaded"]] == [[{"path": parent, "lines": 2}], "1 + 2"]

    def test_returns_empty_counts_when_the_project_has_no_memory_files(self):
        # Arrange
        deps = fs_stub({})
        # Act
        result = mod.count_context(ROOT, deps)
        # Assert
        assert [result["project"], result["rules"], result["alwaysLoaded"]] == [[], [], "0 + 0"]

    def test_skips_imports_outside_the_root_missing_imports_cycles_and_hops_past_the_limit(self):
        # Arrange
        files = {
            at("CLAUDE.md"): "@../outside.md\n@missing.md\n@h1.md\n",
            os.path.abspath("/stub/outside.md"): "secret\n",
            at("h1.md"): "@CLAUDE.md\n@h2.md\n",
            at("h2.md"): "@h3.md\n",
            at("h3.md"): "@h4.md\n",
            at("h4.md"): "@h5.md\n",
            at("h5.md"): "too deep\n",
        }
        # Act
        result = mod.count_context(ROOT, fs_stub(files))
        # Assert
        assert [f["path"] for f in result["project"]] == ["CLAUDE.md", "h1.md", "h2.md", "h3.md", "h4.md"]

    def test_does_not_read_tracked_files_when_no_rule_is_path_scoped(self):
        # Arrange
        def tracked(_root):
            raise AssertionError("tracked_files must not run")

        deps = fs_stub({at("CLAUDE.md"): "a\n"}, tracked_files=tracked)
        # Act
        result = mod.count_context(ROOT, deps)
        # Assert
        assert result["rules"] == []


SCOPED = {
    at("CLAUDE.md"): "a\n",
    at(".claude", "rules", "scoped.md"): '---\npaths:\n  - "**/*.mjs"\n---\nbody\n',
}


class TestCountContextOutsideAGitRepo:
    def test_counts_glob_matches_from_the_directory_walk_when_tracked_files_returns_none(self):
        # Arrange
        deps = fs_stub(
            SCOPED, tracked_files=lambda root: None, walk_files=lambda root: (["a.mjs", "x/b.mjs", "c.md"], False)
        )
        # Act
        result = mod.count_context(ROOT, deps)
        # Assert
        assert result["rules"] == [{"file": ".claude/rules/scoped.md", "globs": [{"glob": "**/*.mjs", "matches": 2}]}]

    def test_passes_the_root_to_the_walk(self):
        # Arrange
        roots = []

        def walk(root):
            roots.append(root)
            return [], False

        deps = fs_stub(SCOPED, tracked_files=lambda root: None, walk_files=walk)
        # Act
        mod.count_context(ROOT, deps)
        # Assert
        assert roots == [ROOT]

    def test_reports_a_capped_walk(self):
        # Arrange
        deps = fs_stub(SCOPED, tracked_files=lambda root: None, walk_files=lambda root: (["a.mjs"], True))
        # Act
        result = mod.count_context(ROOT, deps)
        # Assert
        assert result["walkCapped"] == mod.MAX_WALK_ENTRIES

    def test_does_not_walk_when_git_lists_the_files(self):
        # Arrange
        def walk(_root):
            raise AssertionError("walk_files must not run")

        deps = fs_stub(SCOPED, tracked_files=lambda root: ["a.mjs"], walk_files=walk)
        # Act
        result = mod.count_context(ROOT, deps)
        # Assert
        assert result["rules"][0]["globs"][0]["matches"] == 1

    def test_does_not_walk_when_git_lists_no_tracked_files(self):
        # Arrange
        def walk(_root):
            raise AssertionError("walk_files must not run")

        deps = fs_stub(SCOPED, tracked_files=lambda root: [], walk_files=walk)
        # Act
        result = mod.count_context(ROOT, deps)
        # Assert
        assert result["rules"] == [{"file": ".claude/rules/scoped.md", "globs": [{"glob": "**/*.mjs", "matches": 0}]}]

    def test_does_not_walk_when_no_rule_is_path_scoped(self):
        # Arrange
        def walk(_root):
            raise AssertionError("walk_files must not run")

        deps = fs_stub({at("CLAUDE.md"): "a\n"}, tracked_files=lambda root: None, walk_files=walk)
        # Act
        result = mod.count_context(ROOT, deps)
        # Assert
        assert result["rules"] == []


def completed(returncode=0, stdout="", stderr=""):
    return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)


class TestGitTracked:
    def test_splits_the_nul_separated_listing(self):
        # Arrange
        def run(args, env):
            return completed(stdout="a.mjs\0b/c.md\0")

        # Act
        result = mod.git_tracked(ROOT, run)
        # Assert
        assert result == ["a.mjs", "b/c.md"]

    def test_runs_git_ls_files_against_the_root(self):
        # Arrange
        calls = []

        def run(args, env):
            calls.append(list(args))
            return completed()

        # Act
        mod.git_tracked(ROOT, run)
        # Assert
        assert calls == [["-C", ROOT, "ls-files", "-z"]]

    def test_runs_git_with_the_c_locale_so_the_not_a_repository_message_stays_english(self):
        # Arrange
        envs = []

        def run(args, env):
            envs.append(env)
            return completed()

        # Act
        mod.git_tracked(ROOT, run)
        # Assert
        assert envs[0]["LC_ALL"] == "C"

    def test_returns_none_when_git_reports_that_the_root_is_not_a_repository(self):
        # Arrange
        def run(args, env):
            return completed(128, stderr="fatal: not a git repository")

        # Act
        result = mod.git_tracked(ROOT, run)
        # Assert
        assert result is None

    def test_rethrows_a_128_exit_that_is_not_a_missing_repository(self):
        # Arrange
        def run(args, env):
            return completed(128, stderr="fatal: bad object")

        # Act / Assert
        with pytest.raises(RuntimeError, match="bad object"):
            mod.git_tracked(ROOT, run)

    def test_rethrows_any_other_failure(self):
        # Arrange
        def run(args, env):
            raise FileNotFoundError("git")

        # Act / Assert
        with pytest.raises(FileNotFoundError):
            mod.git_tracked(ROOT, run)


def entry(name, is_dir=False):
    return mod.Entry(name, is_dir, not is_dir)


TREE = {
    ROOT: [entry("b.md"), entry("a.mjs"), entry("src", True), entry(".git", True), entry("node_modules", True)],
    at("src"): [entry("c.mjs"), entry("deep", True)],
    at("src", "deep"): [entry("d.mjs")],
    at(".git"): [entry("HEAD")],
    at("node_modules"): [entry("pkg.js")],
}


class TestWalkFiles:
    def test_lists_nested_regular_files_as_sorted_posix_paths(self):
        # Arrange
        read_dir = TREE.__getitem__
        # Act
        result = mod.walk_files(ROOT, read_dir)
        # Assert
        assert result == (["a.mjs", "b.md", "src/c.mjs", "src/deep/d.mjs"], False)

    def test_skips_git_and_node_modules(self):
        # Arrange
        read_dir = TREE.__getitem__
        # Act
        files, _capped = mod.walk_files(ROOT, read_dir)
        # Assert
        assert [f for f in files if f.startswith((".git", "node_modules"))] == []

    def test_skips_entries_that_are_neither_files_nor_directories(self):
        # Arrange
        link = mod.Entry("link", False, False)
        # Act
        result = mod.walk_files(ROOT, lambda path: [link, entry("a.md")])
        # Assert
        assert result == (["a.md"], False)

    def test_returns_an_empty_list_for_an_empty_directory(self):
        # Arrange
        def read_dir(_path):
            return []

        # Act
        result = mod.walk_files(ROOT, read_dir)
        # Assert
        assert result == ([], False)

    def test_skips_an_unreadable_subdirectory(self):
        # Arrange
        def read_dir(path):
            if path == at("src"):
                raise PermissionError("denied")
            return TREE[path]

        # Act
        files, _capped = mod.walk_files(ROOT, read_dir)
        # Assert
        assert files == ["a.mjs", "b.md"]

    def test_rethrows_an_unreadable_root(self):
        # Arrange
        def read_dir(path):
            raise PermissionError("denied")

        # Act / Assert
        with pytest.raises(PermissionError):
            mod.walk_files(ROOT, read_dir)

    def test_reports_the_cap_when_the_walk_is_cut_short(self, monkeypatch):
        # Arrange
        monkeypatch.setattr(mod, "MAX_WALK_ENTRIES", 2)

        def read_dir(_path):
            return [entry("a"), entry("b"), entry("c")]

        # Act
        files, capped = mod.walk_files(ROOT, read_dir)
        # Assert
        assert [len(files), capped] == [2, True]


class TestMain:
    def test_prints_the_json_counts_and_returns_0(self):
        # Arrange
        deps = fs_stub({at("CLAUDE.md"): "a\n"})
        # Act
        code = mod.main([ROOT], deps)
        # Assert
        assert [code, '"lines":1' in deps.logs[0]] == [0, True]

    def test_accepts_a_different_project_directory(self):
        # Arrange
        other = os.path.abspath("/stub/other")
        deps = fs_stub({os.path.join(other, "CLAUDE.md"): "a\nb\n"})
        # Act
        code = mod.main([other], deps)
        # Assert
        assert [code, f'"root":"{other}"' in deps.logs[0]] == [0, True]

    @pytest.mark.parametrize("argv", [[], ["a", "b"]])
    def test_prints_usage_and_returns_2_without_exactly_one_argument(self, argv):
        # Arrange
        deps = fs_stub({})
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert [code, deps.errors[0].startswith("usage:")] == [2, True]

    def test_returns_1_when_the_directory_does_not_exist(self):
        # Arrange
        deps = fs_stub({})
        # Act
        code = mod.main([ROOT], deps)
        # Assert
        assert [code, "does not exist" in deps.errors[0], deps.logs] == [1, True, []]
