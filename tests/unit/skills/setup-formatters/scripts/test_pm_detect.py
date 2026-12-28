import json

import pytest
from support import load_script

mod = load_script("skills/setup-formatters/scripts/pm_detect.py")


def fs_stub(files):
    """Stub deps over an in-memory map of absolute path to content."""
    return mod.Deps(
        exists=lambda p: p in files, read_file=lambda p: files[p], log=lambda _t: None, error=lambda _t: None
    )


class TestSanitizeName:
    @pytest.mark.parametrize(
        ("name", "expected"),
        [
            ("My App!!v2", "my-app-v2"),
            ("._-site", "site"),
            ("...", "project"),
            ("web_app-1.0", "web_app-1.0"),
        ],
    )
    def test_sanitizes_a_dir_name(self, name, expected):
        # Arrange / Act
        result = mod.sanitize_name(name)
        # Assert
        assert result == expected


class TestManagerFromField:
    @pytest.mark.parametrize(("field", "expected"), [("pnpm@9.1.0+sha512.abc", "pnpm"), ("bun", "bun")])
    def test_returns_a_known_manager(self, field, expected):
        # Arrange / Act
        result = mod.manager_from_field(field)
        # Assert
        assert result == expected

    @pytest.mark.parametrize("field", ["deno@2.0.0", None, 5])
    def test_returns_none_for_an_unknown_manager_or_a_non_string(self, field):
        # Arrange / Act
        result = mod.manager_from_field(field)
        # Assert
        assert result is None


class TestDetectPackage:
    def test_uses_the_root_for_a_workspaces_package_json(self):
        # Arrange
        deps = fs_stub({"/r/package.json": '{"workspaces":["a"]}', "/r/a/package.json": "{}", "/r/pnpm-lock.yaml": ""})
        # Act
        result = mod.detect_package("/r", "/r/a", deps)
        # Assert
        assert (result["pkg"], result["manager"], result["source"]) == (".", "pnpm", "lockfile")

    def test_prefers_the_package_manager_field_over_a_lockfile(self):
        # Arrange
        deps = fs_stub({"/r/package.json": '{"packageManager":"yarn@4.1.0"}', "/r/package-lock.json": ""})
        # Act
        result = mod.detect_package("/r", "/r", deps)
        # Assert
        assert (result["manager"], result["source"]) == ("yarn", "packageManager")

    def test_finds_the_nearest_package_json_below_the_root(self):
        # Arrange
        deps = fs_stub({"/r/app/package.json": "{}", "/r/app/src": ""})
        # Act
        result = mod.detect_package("/r", "/r/app/src", deps)
        # Assert
        assert (result["dir"], result["pkg"], result["packageJson"]) == ("/r/app", "app", True)

    def test_defaults_to_npm_with_no_lockfile_and_names_a_missing_package_json(self):
        # Arrange
        deps = fs_stub({})
        # Act
        result = mod.detect_package("/work/My Repo", "/work/My Repo", deps)
        # Assert
        assert (result["manager"], result["source"], result["packageJson"], result["name"]) == (
            "npm",
            "default",
            False,
            "my-repo",
        )

    def test_reports_unknown_for_lockfiles_of_several_managers_in_one_dir(self):
        # Arrange
        deps = fs_stub({"/r/package.json": "{}", "/r/yarn.lock": "", "/r/package-lock.json": ""})
        # Act
        result = mod.detect_package("/r", "/r", deps)
        # Assert
        assert (result["manager"], result["lockfiles"]) == ("unknown", ["yarn.lock", "package-lock.json"])

    def test_counts_bun_lock_and_bun_lockb_as_one_manager(self):
        # Arrange
        deps = fs_stub({"/r/package.json": "{}", "/r/bun.lock": "", "/r/bun.lockb": ""})
        # Act
        result = mod.detect_package("/r", "/r", deps)
        # Assert
        assert result["manager"] == "bun"

    def test_falls_back_to_a_root_lockfile_when_the_package_dir_has_none(self):
        # Arrange
        deps = fs_stub({"/r/app/package.json": "{}", "/r/yarn.lock": ""})
        # Act
        result = mod.detect_package("/r", "/r/app", deps)
        # Assert
        assert result["manager"] == "yarn"

    def test_treats_an_invalid_package_json_as_absent_and_uses_the_lockfile(self):
        # Arrange
        deps = fs_stub({"/r/package.json": "not json", "/r/yarn.lock": ""})
        # Act
        result = mod.detect_package("/r", "/r", deps)
        # Assert
        assert (result["manager"], result["source"]) == ("yarn", "lockfile")

    def test_rethrows_a_read_error_that_is_not_a_json_syntax_error(self):
        # Arrange
        def denied(_path):
            raise PermissionError("denied")

        deps = mod.Deps(exists=lambda _p: True, read_file=denied)
        # Act / Assert
        with pytest.raises(PermissionError):
            mod.detect_package("/r", "/r", deps)


def run(argv, files, **overrides):
    out, errs = [], []
    deps = mod.Deps(exists=lambda p: p in files, read_file=lambda p: files[p], log=out.append, error=errs.append)
    deps.realpath = lambda p: p
    for name, value in overrides.items():
        setattr(deps, name, value)
    return mod.main(argv, deps), out, errs


class TestMain:
    def test_prints_json_and_returns_0_for_a_valid_root(self):
        # Arrange
        files = {"/r/package.json": "{}"}
        # Act
        code, out, _errs = run(["--root", "/r"], files)
        # Assert
        assert (code, json.loads(out[0])["manager"]) == (0, "npm")

    def test_prints_the_ok_and_errors_fields_first(self):
        # Arrange
        files = {"/r/package.json": "{}"}
        # Act
        _code, out, _errs = run(["--root", "/r"], files)
        # Assert
        assert out[0].startswith('{"ok":true,"errors":[],"dir":"/r"')

    def test_returns_2_for_a_missing_root(self):
        # Arrange / Act
        code, _out, errs = run([], {})
        # Assert
        assert code == 2
        assert "usage" in errs[0]

    def test_returns_2_for_a_relative_root(self):
        # Arrange / Act
        code, _out, _errs = run(["--root", "rel"], {})
        # Assert
        assert code == 2

    def test_returns_2_when_cwd_is_outside_root(self):
        # Arrange / Act
        code, _out, errs = run(["--root", "/r", "--cwd", "/other"], {})
        # Assert
        assert code == 2
        assert "inside --root" in errs[0]

    def test_returns_2_when_cwd_is_the_parent_of_root(self):
        # Arrange / Act
        code, _out, _errs = run(["--root", "/r/app", "--cwd", "/r"], {})
        # Assert
        assert code == 2

    def test_accepts_a_cwd_below_root(self):
        # Arrange
        files = {"/r/pkg/package.json": "{}"}
        # Act
        code, out, _errs = run(["--root", "/r", "--cwd", "/r/pkg"], files)
        # Assert
        assert (code, json.loads(out[0])["pkg"]) == (0, "pkg")

    @pytest.mark.parametrize(
        ("root", "cwd"), [("/r", "/link/pkg"), ("/link", "/r/pkg")], ids=["cwd is a link", "root is a link"]
    )
    def test_accepts_a_path_reached_through_a_symlink(self, root, cwd):
        # Arrange
        links = {"/link": "/r", "/link/pkg": "/r/pkg"}
        files = {"/r/pkg/package.json": "{}"}
        # Act
        code, out, _errs = run(["--root", root, "--cwd", cwd], files, realpath=lambda p: links.get(p, p))
        # Assert
        assert (code, json.loads(out[0])["pkg"]) == (0, "pkg")

    def test_returns_2_when_a_cwd_below_root_resolves_outside_it(self):
        # Arrange
        links = {"/r/out": "/elsewhere"}
        # Act
        code, _out, errs = run(["--root", "/r", "--cwd", "/r/out"], {}, realpath=lambda p: links.get(p, p))
        # Assert
        assert code == 2
        assert "inside --root" in errs[0]

    def test_returns_2_for_a_relative_cwd_even_when_it_would_resolve_inside_root(self):
        # Arrange / Act
        code, _out, _errs = run(["--root", "/r", "--cwd", "rel"], {}, realpath=lambda _p: "/r")
        # Assert
        assert code == 2
