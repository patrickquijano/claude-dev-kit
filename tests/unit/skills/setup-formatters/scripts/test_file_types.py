import json

import pytest
from support import load_script

mod = load_script("skills/setup-formatters/scripts/file_types.py")


def deps_stub(files, logs=None, errors=None, untracked=()):
    """Stub deps over an in-memory map of absolute path to first bytes (None = not a regular file)."""

    def list_files(root, *select):
        listed = [path for path in files if (path in untracked) == ("--others" in select)]
        return b"\0".join(path.removeprefix(f"{root}/").encode() for path in listed) + b"\0"

    return mod.Deps(
        list_files=list_files,
        read_head=lambda path: files[path],
        log=(logs if logs is not None else []).append,
        error=(errors if errors is not None else []).append,
    )


class TestInterpreter:
    @pytest.mark.parametrize(
        ("head", "expected"),
        [
            (b"#!/bin/sh\necho", "sh"),
            (b"#!/usr/bin/env bash\n", "bash"),
            (b"#!/usr/bin/env -S python3.12 -u\n", "python"),
            (b"#! /usr/bin/env FOO=1 node\r\n", "node"),
        ],
    )
    def test_names_the_interpreter(self, head, expected):
        # Arrange / Act
        result = mod.interpreter(head)
        # Assert
        assert result == expected

    @pytest.mark.parametrize("head", [b"", b"echo hi\n", b"#!", b"#!/usr/bin/env\n"])
    def test_returns_none_without_an_interpreter(self, head):
        # Arrange / Act
        result = mod.interpreter(head)
        # Assert
        assert result is None


class TestClassify:
    @pytest.mark.parametrize(
        ("path", "head", "expected"),
        [
            ("src/App.TSX", b"x", ("extension", "tsx")),
            ("bin/run", b"#!/bin/bash\n", ("shebang", "bash")),
            (".husky/commit-msg", b"npx x\n", ("name", "commit-msg")),
            (".gitignore", b"dist/\n", ("name", ".gitignore")),
        ],
    )
    def test_groups_a_text_file(self, path, head, expected):
        # Arrange / Act
        result = mod.classify(path, head)
        # Assert
        assert result == expected

    @pytest.mark.parametrize(
        ("path", "head", "expected"),
        [
            ("icon.png", b"\x89PNG\0", ("binary", "png")),
            ("tool", b"\x7fELF\0", ("binary", "tool")),
            ("link.js", None, ("skipped", "symlink, submodule, or deleted")),
        ],
    )
    def test_keeps_a_file_no_tool_reads_out_of_the_text_types(self, path, head, expected):
        # Arrange / Act
        result = mod.classify(path, head)
        # Assert
        assert result == expected


class TestInventory:
    def test_counts_every_path_once_with_the_largest_group_first(self):
        # Arrange
        deps = deps_stub({"/r/a.js": b"", "/r/b.js": b"", "/r/c.py": b"", "/r/d.png": b"\0"})
        # Act
        result = mod.inventory("/r", deps)
        # Assert
        assert result["total"] == sum(group["count"] for group in result["groups"]) == 4
        assert result["groups"][0] == {"kind": "extension", "key": "js", "count": 2, "paths": ["a.js", "b.js"]}

    def test_lists_every_shebang_path_and_samples_the_rest(self):
        # Arrange
        files = {f"/r/run{n}": b"#!/bin/sh\n" for n in range(5)} | {f"/r/{n}.js": b"" for n in range(5)}
        # Act
        groups = {group["key"]: group["paths"] for group in mod.inventory("/r", deps_stub(files))["groups"]}
        # Assert
        assert (len(groups["sh"]), len(groups["js"])) == (5, mod.SAMPLES)

    @pytest.mark.parametrize("path", [".env", "app/.env.local", "certs/server.PEM", "id.key"])
    def test_never_opens_a_secret_bearing_file(self, path):
        # Arrange
        opened = []
        deps = deps_stub({f"/r/{path}": b"SECRET"})
        deps.read_head = opened.append
        # Act
        result = mod.inventory("/r", deps)
        # Assert
        assert (opened, result["total"]) == ([], 1)

    def test_returns_no_groups_for_an_empty_repo(self):
        # Arrange
        deps = deps_stub({})
        # Act
        result = mod.inventory("/r", deps)
        # Assert
        assert result == {"total": 0, "groups": []}

    @pytest.mark.parametrize("path", ["node_modules/a/i.js", "web/node_modules/a/i.js", "vendor/composer/y.php"])
    def test_skips_an_untracked_installed_package_without_opening_it(self, path):
        # Arrange
        opened = []
        deps = deps_stub({f"/r/{path}": b""}, untracked={f"/r/{path}"})
        deps.read_head = opened.append
        # Act
        result = mod.inventory("/r", deps)
        # Assert
        group = {"kind": "skipped", "key": "untracked installed package", "count": 1, "paths": [path]}
        assert (opened, result) == ([], {"total": 1, "groups": [group]})

    @pytest.mark.parametrize(
        ("path", "untracked"),
        [
            ("node_modules/a/i.js", False),
            ("vendor/x/i.js", False),
            ("vendor/widget/a.js", True),
            ("vendor.js", True),
            ("src/my_vendor/i.js", True),
        ],
    )
    def test_counts_a_tracked_package_file_and_a_similar_name(self, path, untracked):
        # Arrange
        files = {f"/r/{path}": b""}
        # Act
        result = mod.inventory("/r", deps_stub(files, untracked=files if untracked else ()))
        # Assert
        assert result["groups"] == [{"kind": "extension", "key": "js", "count": 1, "paths": [path]}]


class TestVendorDirs:
    @pytest.mark.parametrize("proof", ["modules.txt", "autoload.php", "composer/a.php", "bundle/a.rb"])
    def test_names_a_directory_with_proof(self, proof):
        # Arrange / Act
        result = mod.vendor_dirs([f"web/vendor/{proof}"])
        # Assert
        assert result == {"web/vendor/"}

    @pytest.mark.parametrize("path", ["vendor/widget/a.js", "vendor/widget/modules.txt", "vendors/autoload.php"])
    def test_leaves_out_one_without_proof(self, path):
        # Arrange / Act
        result = mod.vendor_dirs([path])
        # Assert
        assert result == set()


class TestInPackageDir:
    @pytest.mark.parametrize("path", ["vendor/a.php", "a/node_modules/b/c.js"])
    def test_is_true_below_a_package_directory(self, path):
        # Arrange / Act
        result = mod.in_package_dir(path, {"vendor/"})
        # Assert
        assert result is True

    @pytest.mark.parametrize("path", ["vendor", "vendor.js", "web/vendor/a.js", "src/node_modules", "vendors/a.php"])
    def test_is_false_for_a_file_name_or_a_similar_directory(self, path):
        # Arrange / Act
        result = mod.in_package_dir(path, {"vendor/"})
        # Assert
        assert result is False


class TestMain:
    def test_prints_one_json_line(self):
        # Arrange
        logs = []
        # Act
        code = mod.main(["--root", "/r"], deps_stub({"/r/a.go": b"package a"}, logs))
        # Assert
        out = json.loads(logs[0])
        assert (code, out["ok"], out["total"]) == (0, True, 1)

    def test_escapes_a_non_ascii_path(self):
        # Arrange
        logs = []
        # Act
        code = mod.main(["--root", "/r"], deps_stub({"/r/é.md": b""}, logs))
        # Assert
        assert (code, logs[0].isascii()) == (0, True)

    @pytest.mark.parametrize("argv", [[], ["--root", "rel"], ["--roo", "/r"]])
    def test_returns_2_for_a_missing_or_relative_root(self, argv):
        # Arrange
        logs, errors = [], []
        # Act
        code = mod.main(argv, deps_stub({}, logs, errors))
        # Assert
        assert (code, logs, errors[0].startswith("usage:")) == (2, [], True)
