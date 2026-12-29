import errno
import json
import os
from datetime import datetime

import pytest
from support import load_script

mod = load_script("skills/address-open-items/scripts/open_items.py")

ROOT = os.path.join(os.sep, "repo")
TMP = os.path.join(os.sep, "tmp")
ITEMS = os.path.join(TMP, "items.json")
CLAUDE = os.path.join(ROOT, ".claude")
FOLDER = os.path.join(CLAUDE, "open")
NOW = datetime(2026, 1, 2, 3, 4, 5)


def path_of(name):
    return os.path.join(FOLDER, name)


def saved(title, mark=" ", where="`a.py`"):
    return f"- [{mark}] **{title}.**\n  - Where: {where}\n  - Impact: i\n  - Fix: f\n"


def item(title="Retry has no timeout", where=("a.py",), impact="i", fix="f"):
    return {"title": title, "where": list(where), "impact": impact, "fix": fix}


class Fake:
    """An in-memory file system, clock, and output sink behind `mod.Deps`."""

    def __init__(self, files=None, dirs=(), links=None, items=None):
        self.files = dict(files or {})
        self.dirs = {ROOT, TMP, *dirs}
        self.links = dict(links or {})
        self.logs, self.errors, self.writes = [], [], []
        if items is not None:
            self.files[ITEMS] = items if isinstance(items, str) else json.dumps(items)
        if any(path.startswith(FOLDER + os.sep) for path in self.files):
            self.dirs |= {CLAUDE, FOLDER}

    def lexists(self, path):
        return path in self.files or path in self.dirs or path in self.links

    def realpath(self, path):
        target = self.links.get(path, path)
        if target not in self.files and target not in self.dirs:
            raise FileNotFoundError(path)
        return target

    def listdir(self, path):
        entries = [*self.files, *self.dirs, *self.links]
        return [os.path.basename(p) for p in entries if os.path.dirname(p) == path]

    def read_file(self, path):
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def write_file(self, path, text):
        self.writes.append(path)
        self.files[path] = text

    def create_file(self, path, text):
        if self.lexists(path):
            raise FileExistsError(path)
        self.write_file(path, text)

    def remove(self, path):
        self.writes.append(path)
        del self.files[path]

    def deps(self):
        return mod.Deps(
            log=self.logs.append,
            error=self.errors.append,
            realpath=self.realpath,
            is_symlink=lambda p: p in self.links,
            lexists=self.lexists,
            is_dir=lambda p: self.links.get(p, p) in self.dirs,
            is_file=lambda p: self.links.get(p, p) in self.files,
            listdir=self.listdir,
            makedirs=lambda p: self.dirs.update({CLAUDE, p}),
            read_file=self.read_file,
            write_file=self.write_file,
            create_file=self.create_file,
            remove=self.remove,
            now=lambda: NOW,
            tmpdirs=lambda: [TMP],
        )

    def run(self, *argv):
        code = mod.main(list(argv), self.deps())
        out = json.loads(self.logs[-1]) if self.logs else None
        return code, out


def deps_failing_at_claude(fake, number):
    def realpath(path):
        if path == CLAUDE:
            raise OSError(number, "resolve failed")
        return fake.realpath(path)

    deps = fake.deps()
    deps.realpath = realpath
    return deps


class TestNormalizeTitle:
    def test_folds_case_markup_and_spacing(self):
        # Arrange / Act
        result = mod.normalize_title("  **Retry**   has NO `timeout`.  ")
        # Assert
        assert result == "retry has no timeout"

    def test_applies_nfkc_to_compatibility_characters(self):
        # Arrange / Act
        result = mod.normalize_title("\uff26\uff55\uff4c\uff4c width!?:;")
        # Assert
        assert result == "full width"

    def test_keeps_different_words_different(self):
        # Arrange / Act
        first, second = mod.normalize_title("Retry has a timeout"), mod.normalize_title("Retry has no timeout")
        # Assert
        assert first != second

    def test_returns_empty_for_markup_only(self):
        # Arrange / Act
        result = mod.normalize_title("** ` . **")
        # Assert
        assert result == ""


class TestNormalizePath:
    @pytest.mark.parametrize("raw", ["./src/a.py", "src/a.py:12", "src/a.py:12:3", "src/a.py:12-20"])
    def test_strips_the_dot_prefix_and_line_suffix(self, raw):
        # Arrange / Act
        result = mod.normalize_path(raw)
        # Assert
        assert result == "src/a.py"

    def test_keeps_a_plain_path(self):
        # Arrange / Act
        result = mod.normalize_path(".claude/CLAUDE.md")
        # Assert
        assert result == ".claude/CLAUDE.md"

    @pytest.mark.parametrize("raw", ["build-subagent --yes", "a:b.py"])
    def test_leaves_a_non_line_suffix(self, raw):
        # Arrange / Act
        result = mod.normalize_path(raw)
        # Assert
        assert result == raw


class TestItemKey:
    def test_is_12_hex_chars(self):
        # Arrange / Act
        key = mod.item_key("Retry", ["a.py"])
        # Assert
        assert len(key) == 12
        assert set(key) <= set("0123456789abcdef")

    def test_ignores_path_order_repeats_and_lines(self):
        # Arrange / Act
        first = mod.item_key("Retry.", ["b.py", "a.py:3"])
        second = mod.item_key("retry", ["./a.py", "b.py", "a.py"])
        # Assert
        assert first == second

    def test_differs_by_path(self):
        # Arrange / Act
        first, second = mod.item_key("Retry", ["a.py"]), mod.item_key("Retry", ["b.py"])
        # Assert
        assert first != second

    def test_differs_by_title(self):
        # Arrange / Act
        first, second = mod.item_key("Retry", []), mod.item_key("Cache", [])
        # Assert
        assert first != second


class TestParseItems:
    def test_reads_the_fields_of_an_item(self):
        # Arrange
        text = "# Open items\n\n- [ ] **T.**\n  - Where: `a.py:3`, `b.py`\n  - Impact: slow\n  - Fix: cache\n"
        # Act
        found = mod.parse_items(text)
        # Assert
        assert found == [
            {
                "line": 3,
                "ticked": False,
                "title": "T",
                "where": ["a.py:3", "b.py"],
                "impact": "slow",
                "fix": "cache",
            }
        ]

    @pytest.mark.parametrize("mark", ["x", "X"])
    def test_reads_a_ticked_item_with_crlf_lines(self, mark):
        # Arrange
        text = f"- [{mark}] **T.**\r\n  - Where: a.py, b.py\r\n"
        # Act
        found = mod.parse_items(text)
        # Assert
        assert [found[0]["ticked"], found[0]["where"]] == [True, ["a.py", "b.py"]]

    def test_reads_an_unknown_where_as_empty(self):
        # Arrange
        text = "- [ ] **T.**\n  - Where: Unknown; the reload read `x@y`.\n"
        # Act
        found = mod.parse_items(text)
        # Assert
        assert found[0]["where"] == []

    def test_ignores_an_indented_or_malformed_checkbox(self):
        # Arrange
        text = "  - [ ] nested\n- [] none\n- [y] other\n* [ ] star\n"
        # Act
        found = mod.parse_items(text)
        # Assert
        assert found == []

    def test_ends_a_block_at_the_first_unindented_line(self):
        # Arrange
        text = "- [ ] **T.**\n\n  - Impact: not part of it\n"
        # Act
        found = mod.parse_items(text)
        # Assert
        assert found[0]["impact"] == ""

    def test_keeps_every_path_of_a_wrapped_where(self):
        # Arrange
        text = "- [ ] **T.**\n  - Where: `a.py:3`,\n    `b.py`,\n    `c.py`\n  - Impact: i\n"
        # Act
        found = mod.parse_items(text)
        # Assert
        assert [found[0]["where"], found[0]["impact"]] == [["a.py:3", "b.py", "c.py"], "i"]

    def test_joins_a_wrapped_fix_with_one_space(self):
        # Arrange
        text = "- [ ] **T.**\r\n  - Fix: set a\r\n      timeout on\r\n\tthe request\r\n"
        # Act
        found = mod.parse_items(text)
        # Assert
        assert found[0]["fix"] == "set a timeout on the request"

    def test_joins_a_value_that_starts_on_the_next_line(self):
        # Arrange
        text = "- [ ] **T.**\n  - Impact:\n    requests hang\n"
        # Act
        found = mod.parse_items(text)
        # Assert
        assert found[0]["impact"] == "requests hang"

    @pytest.mark.parametrize(
        "nested",
        ["- sub step", "* sub step", "+ sub step", "1. sub step", "2) sub step", "- [ ] sub step", "- Note: n"],
    )
    def test_does_not_join_a_nested_list_item_or_its_wrapped_text(self, nested):
        # Arrange
        text = f"- [ ] **T.**\n  - Fix: cache\n    {nested}\n      wrapped under it\n"
        # Act
        found = mod.parse_items(text)
        # Assert
        assert found[0]["fix"] == "cache"

    @pytest.mark.parametrize("gap", ["\n", "  \n"], ids=["empty-line", "indented-blank-line"])
    def test_does_not_join_text_after_a_blank_line(self, gap):
        # Arrange
        text = f"- [ ] **T.**\n  - Fix: cache\n{gap}    a later paragraph\n"
        # Act
        found = mod.parse_items(text)
        # Assert
        assert found[0]["fix"] == "cache"

    def test_does_not_join_an_unindented_line_or_text_before_the_first_field(self):
        # Arrange
        text = "- [ ] **T.**\n  loose note\n  - Fix: cache\nunindented\n    after it\n"
        # Act
        found = mod.parse_items(text)
        # Assert
        assert [found[0]["where"], found[0]["impact"], found[0]["fix"]] == [[], "", "cache"]

    def test_does_not_carry_a_field_into_the_next_item(self):
        # Arrange
        text = "- [ ] **One.**\n  - Fix: cache\n- [ ] **Two.**\n    stray text\n"
        # Act
        found = mod.parse_items(text)
        # Assert
        assert [entry["fix"] for entry in found] == ["cache", ""]


class TestCleanItems:
    def test_collapses_whitespace_and_markup(self):
        # Arrange
        data = [item(title="**A**\n- [ ] b.", where=["`a.py`\n"], impact="x\r\n\ny", fix="f\u2028g")]
        # Act
        found = mod.clean_items(data)
        # Assert
        assert found == [{"title": "**A** - [ ] b", "where": ["a.py"], "impact": "x y", "fix": "f g"}]

    def test_replaces_a_lone_surrogate_in_impact(self):
        # Arrange
        data = [item(impact="a\ud800b")]
        # Act
        found = mod.clean_items(data)
        # Assert
        assert found[0]["impact"] == "a?b"

    def test_writes_missing_values_as_unknown_and_drops_an_unknown_path(self):
        # Arrange
        data = [item(where=["unknown", " "], impact="", fix=" ")]
        # Act
        found = mod.clean_items(data)
        # Assert
        assert found == [{"title": "Retry has no timeout", "where": [], "impact": "unknown", "fix": "unknown"}]

    @pytest.mark.parametrize(
        "data",
        [
            {"title": "t"},
            ["t"],
            [item(title="** . **")],
            [item(title=3)],
            [{**item(), "where": "a.py"}],
            [{**item(), "where": [1]}],
            [{**item(), "impact": None}],
            [{"title": "t", "where": [], "impact": "i"}],
        ],
    )
    def test_rejects_a_bad_item(self, data):
        # Arrange / Act / Assert
        with pytest.raises(mod.RefusalError) as caught:
            mod.clean_items(data)
        assert caught.value.code == "bad-items"


class TestRenderFile:
    def test_writes_the_exact_item_format(self):
        # Arrange
        items = [{"title": "T", "where": ["a.py:3", "b.py"], "impact": "slow", "fix": "cache"}]
        # Act
        text = mod.render_file(items)
        # Assert
        assert text == (
            "# Open items\n\n<!-- markdownlint-disable-file -->\n<!-- prettier-ignore-start -->\n\n"
            "- [ ] **T.**\n  - Where: `a.py:3`, `b.py`\n  - Impact: slow\n  - Fix: cache\n"
            "\n<!-- prettier-ignore-end -->\n"
        )

    def test_reads_back_the_same_fields_from_a_file_with_comments(self):
        # Arrange
        url = "https://example.com/a"
        items = mod.clean_items(
            [
                item(title="Export __init__", where=["pkg/__init__.py"], impact=url, fix="add __all__"),
                item(title=f"Check {url}", where=[], impact="__init__ is slow", fix=f"read {url}"),
            ]
        )
        # Act
        parsed = mod.parse_items(mod.render_file(items))
        # Assert
        assert [{name: p[name] for name in ("title", "where", "impact", "fix")} for p in parsed] == items

    def test_writes_an_empty_where_as_unknown(self):
        # Arrange
        items = [{"title": "T", "where": [], "impact": "i", "fix": "f"}]
        # Act
        text = mod.render_file(items)
        # Assert
        assert "  - Where: unknown\n" in text

    def test_round_trips_through_the_parser(self):
        # Arrange
        items = mod.clean_items([item(title="*glob* `x.` ...", where=["a.py"]), item(title="Why?", where=[])])
        # Act
        parsed = mod.parse_items(mod.render_file(items))
        # Assert
        assert [mod.item_key(p["title"], p["where"]) for p in parsed] == [
            mod.item_key(i["title"], i["where"]) for i in items
        ]

    @pytest.mark.parametrize(
        ("title", "expected"),
        [
            ("Lint skips **/*.py", "Lint skips **/*.py"),
            ("**/*.py is skipped", "**/*.py is skipped"),
            ("**/*.py differs from docs/**", "**/*.py differs from docs/**"),
            ("**Retry has no timeout.**", "Retry has no timeout"),
            ("**Lint skips **/*.py**.", "Lint skips **/*.py"),
            ("**a** and **b**", "**a** and **b**"),
            ("**/*.py is not **bold**", "**/*.py is not **bold**"),
            ("**Use** the thing", "**Use** the thing"),
        ],
        ids=[
            "glob-inside",
            "glob-first",
            "glob-both-ends",
            "bold-pair",
            "bold-pair-around-glob",
            "two-bold-spans",
            "glob-first-bold-last",
            "bold-inside",
        ],
    )
    def test_strips_only_a_bold_pair_around_the_whole_title(self, title, expected):
        # Arrange
        items = [item(title=title)]
        # Act
        parsed = mod.parse_items(mod.render_file(mod.clean_items(items)))
        # Assert
        assert parsed[0]["title"] == expected

    def test_adds_no_checkbox_line_from_item_text(self):
        # Arrange
        items = mod.clean_items([item(impact="x\n- [ ] injected", fix="y\n- [x] injected")])
        # Act
        parsed = mod.parse_items(mod.render_file(items))
        # Assert
        assert len(parsed) == 1


class TestSetMark:
    def test_ticks_only_the_checkbox_character(self):
        # Arrange
        text = "h\r\n- [ ] **[ ] t.**\r\nrest"
        # Act
        result = mod.set_mark(text, 2, "x")
        # Assert
        assert result == "h\r\n- [x] **[ ] t.**\r\nrest"

    def test_unticks_a_line(self):
        # Arrange / Act
        result = mod.set_mark("- [X] t\n", 1, " ")
        # Assert
        assert result == "- [ ] t\n"

    @pytest.mark.parametrize("line", [1, 9])
    def test_rejects_a_line_that_holds_no_item(self, line):
        # Arrange / Act / Assert
        with pytest.raises(ValueError, match="no item"):
            mod.set_mark("plain\n", line, "x")


class TestMainList:
    def test_lists_items_by_file_name_then_line(self):
        # Arrange
        fake = Fake({path_of("2.md"): saved("Two"), path_of("1.md"): saved("One") + saved("Three", "x")})
        # Act
        code, out = fake.run("list", ROOT)
        # Assert
        assert code == 0
        assert [(i["title"], i["file"], i["line"], i["ticked"]) for i in out["items"]] == [
            ("One", ".claude/open/1.md", 1, False),
            ("Three", ".claude/open/1.md", 5, True),
            ("Two", ".claude/open/2.md", 1, False),
        ]

    def test_returns_no_items_for_a_missing_folder(self):
        # Arrange
        fake = Fake()
        # Act
        code, out = fake.run("list", ROOT)
        # Assert
        assert (code, out) == (0, {"ok": True, "items": []})

    def test_skips_a_symlinked_file_and_a_non_markdown_file(self):
        # Arrange
        fake = Fake(
            {path_of("note.txt"): saved("Text"), os.path.join(TMP, "out.md"): saved("Outside")},
            links={path_of("link.md"): os.path.join(TMP, "out.md")},
        )
        # Act
        _code, out = fake.run("list", ROOT)
        # Assert
        assert out["items"] == []

    @pytest.mark.parametrize(
        "fake",
        [
            Fake(dirs=[CLAUDE, os.path.join(TMP, "o")], links={FOLDER: os.path.join(TMP, "o")}),
            Fake({FOLDER: "a file"}, dirs=[CLAUDE]),
            Fake(dirs=[os.path.join(TMP, "c")], links={CLAUDE: os.path.join(TMP, "c")}),
            Fake({CLAUDE: "a file"}),
            Fake(links={CLAUDE: os.path.join(TMP, "gone")}),
        ],
        ids=["folder-symlink", "folder-is-a-file", "claude-outside", "claude-is-a-file", "claude-dangling"],
    )
    def test_refuses_an_unsafe_folder(self, fake):
        # Act
        code, out = fake.run("list", ROOT)
        # Assert
        assert (code, out["ok"], out["code"]) == (1, False, "unsafe-path")
        assert fake.writes == []

    def test_refuses_a_symlink_loop(self):
        # Arrange
        fake = Fake(dirs=[CLAUDE])
        deps = deps_failing_at_claude(fake, errno.ELOOP)
        # Act
        code = mod.main(["list", ROOT], deps)
        # Assert
        assert (code, json.loads(fake.logs[-1])["code"]) == (1, "unsafe-path")

    def test_raises_other_resolve_errors(self):
        # Arrange
        fake = Fake(dirs=[CLAUDE])
        deps = deps_failing_at_claude(fake, errno.EACCES)
        # Act / Assert
        with pytest.raises(PermissionError):
            mod.main(["list", ROOT], deps)
        assert fake.logs == []

    def test_refuses_a_missing_root(self):
        # Arrange
        fake = Fake()
        # Act
        code, out = fake.run("list", os.path.join(os.sep, "gone"))
        # Assert
        assert (code, out["code"]) == (1, "bad-root")


class TestMainAdd:
    def test_writes_one_file_and_the_gitignore(self):
        # Arrange
        fake = Fake(items=[item(), item(title="Retry has no timeout.")])
        # Act
        code, out = fake.run("add", ROOT, "--items", ITEMS)
        # Assert
        assert code == 0
        assert out["file"] == ".claude/open/20260102030405.md"
        assert [a["title"] for a in out["added"]] == ["Retry has no timeout"]
        assert fake.files[path_of(".gitignore")] == "*\n"
        assert len(mod.parse_items(fake.files[path_of("20260102030405.md")])) == 1

    def test_merges_the_lines_of_two_new_items_with_one_key(self):
        # Arrange
        fake = Fake(items=[item(where=["a.py:3"]), item(where=["a.py:9", "a.py:3"])])
        # Act
        _code, out = fake.run("add", ROOT, "--items", ITEMS)
        # Assert
        found = mod.parse_items(fake.files[path_of("20260102030405.md")])
        assert [entry["where"] for entry in found] == [["a.py:3", "a.py:9"]]
        assert len(out["added"]) == 1

    @pytest.mark.parametrize(("mark", "outcome"), [(" ", "skipped"), ("x", "reopened")])
    def test_does_not_merge_lines_into_a_saved_item(self, mark, outcome):
        # Arrange
        files = {path_of("1.md"): saved("Retry has no timeout", mark, "`a.py:3`")}
        fake = Fake(files, items=[item(where=["a.py:5"]), item(where=["a.py:9"])])
        # Act
        _code, out = fake.run("add", ROOT, "--items", ITEMS)
        # Assert
        assert (len(out[outcome]), out["added"], out["file"]) == (1, [], None)
        assert fake.files[path_of("1.md")] == saved("Retry has no timeout", where="`a.py:3`")

    def test_takes_the_next_free_second(self):
        # Arrange
        fake = Fake({path_of("20260102030405.md"): saved("Old")}, items=[item()])
        # Act
        _code, out = fake.run("add", ROOT, "--items", ITEMS)
        # Assert
        assert out["file"] == ".claude/open/20260102030406.md"
        assert fake.files[path_of("20260102030405.md")] == saved("Old")

    def test_keeps_an_existing_gitignore(self):
        # Arrange
        fake = Fake({path_of(".gitignore"): "mine\n"}, items=[item()])
        # Act
        fake.run("add", ROOT, "--items", ITEMS)
        # Assert
        assert fake.files[path_of(".gitignore")] == "mine\n"

    def test_skips_a_saved_unticked_item_and_writes_nothing(self):
        # Arrange
        fake = Fake({path_of("1.md"): saved("Retry has no timeout")}, items=[item(where=["./a.py:9"])])
        # Act
        _code, out = fake.run("add", ROOT, "--items", ITEMS)
        # Assert
        assert out["file"] is None
        assert [s["file"] for s in out["skipped"]] == [".claude/open/1.md"]
        assert fake.writes == []

    def test_reopens_a_ticked_item_in_place(self):
        # Arrange
        fake = Fake({path_of("1.md"): saved("Retry has no timeout", "x")}, items=[item()])
        # Act
        _code, out = fake.run("add", ROOT, "--items", ITEMS)
        # Assert
        assert [r["file"] for r in out["reopened"]] == [".claude/open/1.md"]
        assert out["file"] is None
        assert fake.files[path_of("1.md")] == saved("Retry has no timeout")

    def test_skips_a_key_saved_both_ticked_and_unticked(self):
        # Arrange
        files = {path_of("1.md"): saved("Retry has no timeout", "x"), path_of("2.md"): saved("Retry has no timeout")}
        fake = Fake(files, items=[item()])
        # Act
        _code, out = fake.run("add", ROOT, "--items", ITEMS)
        # Assert
        assert [s["file"] for s in out["skipped"]] == [".claude/open/2.md"]
        assert (out["reopened"], out["file"], fake.writes) == ([], None, [])

    def test_reopens_two_ticked_items_of_one_file(self):
        # Arrange
        fake = Fake({path_of("1.md"): saved("One", "x") + saved("Two", "x")}, items=[item("One"), item("Two")])
        # Act
        fake.run("add", ROOT, "--items", ITEMS)
        # Assert
        assert fake.files[path_of("1.md")] == saved("One") + saved("Two")

    def test_refuses_an_items_link_that_leads_outside_the_temp_dir(self):
        # Arrange
        outside = os.path.join(ROOT, "items.json")
        fake = Fake({outside: json.dumps([item()])}, links={ITEMS: outside})
        # Act
        code, out = fake.run("add", ROOT, "--items", ITEMS)
        # Assert
        assert (code, out["code"], fake.writes) == (1, "bad-items", [])

    @pytest.mark.parametrize(
        "items",
        ["not json", '{"title": "t"}', json.dumps([item(), item(title="")])],
        ids=["not-json", "not-a-list", "one-bad-item"],
    )
    def test_writes_nothing_for_bad_items(self, items):
        # Arrange
        fake = Fake(items=items)
        # Act
        code, out = fake.run("add", ROOT, "--items", ITEMS)
        # Assert
        assert (code, out["code"], fake.writes) == (1, "bad-items", [])

    @pytest.mark.parametrize("path", [os.path.join(ROOT, "items.json"), os.path.join(TMP, "gone.json"), TMP])
    def test_refuses_an_items_path_outside_the_temp_dir_or_unreadable(self, path):
        # Arrange
        fake = Fake({os.path.join(ROOT, "items.json"): json.dumps([item()])})
        # Act
        code, out = fake.run("add", ROOT, "--items", path)
        # Assert
        assert (code, out["code"], fake.writes) == (1, "bad-items", [])


class TestMainClose:
    def test_ticks_the_named_item_and_keeps_a_file_with_open_items(self):
        # Arrange
        text = saved("One") + saved("Two")
        fake = Fake({path_of("1.md"): text})
        key = mod.item_key("Two", ["a.py"])
        # Act
        code, out = fake.run("close", ROOT, key)
        # Assert
        assert code == 0
        assert out == {"ok": True, "ticked": [{"key": key, "file": ".claude/open/1.md"}], "deleted": [], "missing": []}
        assert fake.files[path_of("1.md")] == saved("One") + saved("Two", "x")

    @pytest.mark.parametrize(
        ("title", "marks"), [("One", ("x", " ")), ("Two", (" ", "x"))], ids=["line-1-item", "second-item"]
    )
    def test_ticks_one_box_of_a_file_with_a_bom(self, title, marks):
        # Arrange
        fake = Fake({path_of("1.md"): "\ufeff" + saved("One") + saved("Two")})
        # Act
        _code, out = fake.run("close", ROOT, mod.item_key(title, ["a.py"]))
        # Assert
        assert out["deleted"] == []
        assert fake.files[path_of("1.md")] == "\ufeff" + saved("One", marks[0]) + saved("Two", marks[1])

    def test_ticks_two_items_of_one_file(self):
        # Arrange
        fake = Fake({path_of("1.md"): saved("One") + saved("Two") + saved("Three")})
        keys = [mod.item_key("One", ["a.py"]), mod.item_key("Two", ["a.py"])]
        # Act
        fake.run("close", ROOT, *keys)
        # Assert
        assert fake.files[path_of("1.md")] == saved("One", "x") + saved("Two", "x") + saved("Three")

    def test_deletes_a_file_with_no_open_box_left(self):
        # Arrange
        fake = Fake({path_of("1.md"): saved("One"), path_of("2.md"): saved("Two", "x")})
        keys = [mod.item_key("One", ["a.py"]), mod.item_key("Two", ["a.py"])]
        # Act
        _code, out = fake.run("close", ROOT, *keys)
        # Assert
        assert out["deleted"] == [".claude/open/1.md", ".claude/open/2.md"]
        assert [path for path in fake.files if path.endswith(".md")] == []

    def test_changes_only_the_checkbox_of_an_item_with_wrapped_fields(self):
        # Arrange
        wrapped = "- [ ] **One.**\n  - Where: `a.py`,\n    `b.py`\n  - Impact: i\n  - Fix: f\n    and more\n"
        fake = Fake({path_of("1.md"): wrapped + saved("Two")})
        # Act
        _code, out = fake.run("close", ROOT, mod.item_key("One", ["a.py", "b.py"]))
        # Assert
        assert out["missing"] == []
        assert fake.files[path_of("1.md")] == wrapped.replace("- [ ]", "- [x]") + saved("Two")

    def test_keeps_a_rendered_file_while_an_item_is_open(self):
        # Arrange
        text = mod.render_file([item(title="One"), item(title="Two")])
        fake = Fake({path_of("1.md"): text})
        # Act
        _code, out = fake.run("close", ROOT, mod.item_key("One", ["a.py"]))
        # Assert
        assert out["deleted"] == []
        assert fake.files[path_of("1.md")] == text.replace("- [ ] **One", "- [x] **One")

    def test_deletes_a_rendered_file_after_its_last_tick(self):
        # Arrange
        text = mod.render_file([item(title="One"), item(title="Two")])
        fake = Fake({path_of("1.md"): text.replace("- [ ] **One", "- [x] **One")})
        # Act
        _code, out = fake.run("close", ROOT, mod.item_key("Two", ["a.py"]))
        # Assert
        assert out["deleted"] == [".claude/open/1.md"]
        assert path_of("1.md") not in fake.files

    def test_keeps_a_file_that_holds_a_nested_open_box(self):
        # Arrange
        fake = Fake({path_of("1.md"): saved("One") + "  - [ ] sub step\n"})
        # Act
        _code, out = fake.run("close", ROOT, mod.item_key("One", ["a.py"]))
        # Assert
        assert out["deleted"] == []

    def test_reports_an_unknown_key_as_missing_and_writes_nothing(self):
        # Arrange
        fake = Fake({path_of("1.md"): saved("One", "x")})
        # Act
        _code, out = fake.run("close", ROOT, "0" * 12)
        # Assert
        assert (out["missing"], out["ticked"], out["deleted"], fake.writes) == (["0" * 12], [], [], [])

    @pytest.mark.parametrize("key", ["xyz", "ABCDEF012345", "0" * 13])
    def test_rejects_a_bad_key(self, key):
        # Arrange
        fake = Fake()
        # Act
        code = mod.main(["close", ROOT, key], fake.deps())
        # Assert
        assert (code, len(fake.errors), fake.logs) == (2, 1, [])

    @pytest.mark.parametrize(
        "argv",
        [[], ["list"], ["list", ""], ["add", ROOT], ["close", ROOT], ["list", ROOT, "--all"], ["drop", ROOT]],
    )
    def test_rejects_bad_arguments(self, argv):
        # Arrange
        fake = Fake()
        # Act
        code = mod.main(argv, fake.deps())
        # Assert
        assert (code, len(fake.errors), fake.logs) == (2, 1, [])


class TestEntry:
    @pytest.mark.parametrize("code", [0, 2])
    def test_returns_the_exit_code_of_main(self, monkeypatch, code):
        # Arrange
        monkeypatch.setattr(mod, "main", lambda argv: code)
        # Act
        result = mod.entry()
        # Assert
        assert result == code

    @pytest.mark.parametrize(
        ("error", "line"),
        [
            (PermissionError("denied\nmore"), "open-items: denied\n"),
            (KeyError(), "open-items: KeyError\n"),
            (ValueError("x" * 301), f"open-items: {'x' * 300}\n"),
        ],
    )
    def test_prints_one_line_for_an_unexpected_error(self, monkeypatch, capsys, error, line):
        # Arrange
        def fail(argv):
            raise error

        monkeypatch.setattr(mod, "main", fail)
        # Act
        result = mod.entry()
        # Assert
        assert (result, capsys.readouterr().err) == (1, line)
