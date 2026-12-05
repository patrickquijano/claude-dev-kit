import json

import pytest
from hook_io import Result
from support import load_script

mod = load_script("hooks/scripts/lib/tools.py")


def deps(files=(), which=(), env=None, win=False, run=None, texts=None):
    """Stubbed Deps: `files` exist, `which` names are on PATH, `texts` are file contents."""
    texts = texts or {}

    def read_bytes(path):
        if path not in texts:
            raise FileNotFoundError(path)
        return texts[path].encode()

    return mod.Deps(
        is_file=set(files).__contains__,
        which=lambda cmd, _path: "/bin/" + cmd if cmd in which else None,
        run=run or (lambda *_a, **_k: Result(0)),
        win=win,
        env=env or {"PATH": "/bin"},
        read_bytes=read_bytes,
    )


class TestKeyOf:
    @pytest.mark.parametrize(("path", "key"), [("/a/B.MD", "md"), ("x.tar.yaml", "yaml"), ("/a/.hidden", "")])
    def test_returns_the_lowercased_extension(self, path, key):
        # Arrange / Act
        result = mod.key_of(path)
        # Assert
        assert result == key

    @pytest.mark.parametrize("path", ["Dockerfile", "/a/Dockerfile.dev"])
    def test_maps_dockerfiles_to_dockerfile(self, path):
        # Arrange / Act
        result = mod.key_of(path)
        # Assert
        assert result == "dockerfile"

    def test_does_not_treat_a_dockerignore_as_a_dockerfile(self):
        # Arrange / Act
        result = mod.key_of("Dockerfile.dev.dockerignore")
        # Assert
        assert result == "dockerignore"

    def test_returns_an_empty_key_without_an_extension(self):
        # Arrange / Act
        result = mod.key_of("Makefile")
        # Assert
        assert result == ""


class TestTable:
    def test_has_tools_for_yaml_and_markdown(self):
        # Arrange / Act
        keys = {"yaml", "md"} <= set(mod.TABLE)
        # Assert
        assert keys is True

    def test_has_none_for_an_unknown_extension(self):
        # Arrange / Act
        result = mod.TABLE.get("zzz")
        # Assert
        assert result is None


class TestInstalled:
    def test_finds_the_project_local_bin(self):
        # Arrange
        d = deps(files={"/p/node_modules/.bin/prettier"})
        # Act
        result = mod.installed("prettier", "/p", d)
        # Assert
        assert result is True

    def test_is_false_without_a_project_local_bin(self):
        # Arrange / Act
        result = mod.installed("prettier", "/p", deps())
        # Assert
        assert result is False

    def test_tries_pathext_suffixes_on_windows(self):
        # Arrange
        d = deps(files={"/p/node_modules/.bin/prettier.CMD"}, win=True, env={"PATHEXT": ".EXE;.CMD"})
        # Act
        result = mod.installed("prettier", "/p", d)
        # Assert
        assert result is True

    def test_does_not_try_suffixes_off_windows(self):
        # Arrange
        d = deps(files={"/p/node_modules/.bin/prettier.CMD"})
        # Act
        result = mod.installed("prettier", "/p", d)
        # Assert
        assert result is False


class TestHasPackageKey:
    def test_is_true_when_the_key_exists(self):
        # Arrange
        d = deps(texts={"/p/package.json": json.dumps({"prettier": {}})})
        # Act
        result = mod.has_package_key("prettier", "/p", d)
        # Assert
        assert result is True

    @pytest.mark.parametrize("text", ["{}", "not json", "[]", "null"])
    def test_is_false_without_the_key_or_for_bad_json(self, text):
        # Arrange
        d = deps(texts={"/p/package.json": text})
        # Act
        result = mod.has_package_key("prettier", "/p", d)
        # Assert
        assert result is False

    def test_is_false_when_package_json_is_missing(self):
        # Arrange / Act
        result = mod.has_package_key("prettier", "/p", deps())
        # Assert
        assert result is False

    def test_lets_an_unexpected_read_error_bubble(self):
        # Arrange
        d = deps()

        def denied(_path):
            raise PermissionError("no")

        d.read_bytes = denied
        # Act / Assert
        with pytest.raises(PermissionError):
            mod.has_package_key("prettier", "/p", d)


class TestAvailable:
    def test_npx_step_is_available_when_installed(self):
        # Arrange
        d = deps(files={"/p/node_modules/.bin/prettier"})
        # Act
        result = mod.available(mod.PRETTIER, "/p", d)
        # Assert
        assert result is True

    def test_npx_step_is_available_when_a_config_exists(self):
        # Arrange
        d = deps(files={"/p/.prettierrc"})
        # Act
        result = mod.available(mod.PRETTIER, "/p", d)
        # Assert
        assert result is True

    def test_npx_step_is_available_when_package_json_has_its_key(self):
        # Arrange
        d = deps(texts={"/p/package.json": '{"prettier":{}}'})
        # Act
        result = mod.available(mod.PRETTIER, "/p", d)
        # Assert
        assert result is True

    def test_npx_step_is_unavailable_when_neither_installed_nor_configured(self):
        # Arrange / Act
        result = mod.available(mod.PRETTIER, "/p", deps())
        # Assert
        assert result is False

    def test_require_config_step_is_unavailable_when_installed_but_unconfigured(self):
        # Arrange
        d = deps(files={"/p/node_modules/.bin/eslint"})
        # Act
        result = mod.available(mod.ESLINT, "/p", d)
        # Assert
        assert result is False

    def test_native_tool_is_found_on_path(self):
        # Arrange
        step = mod.Step(kind="Lint", cmd="yamllint")
        # Act
        result = mod.available(step, "/p", deps(which={"yamllint"}))
        # Assert
        assert result is True

    def test_native_tool_is_unavailable_when_not_on_path(self):
        # Arrange
        step = mod.Step(kind="Lint", cmd="yamllint")
        # Act
        result = mod.available(step, "/p", deps())
        # Assert
        assert result is False

    def test_step_with_configs_needs_one_of_them(self):
        # Arrange
        step = mod.Step(kind="Lint", cmd="tool", configs=("tool.cfg",))
        # Act
        result = mod.available(step, "/p", deps(which={"tool"}))
        # Assert
        assert result is False

    def test_relative_command_resolves_against_the_project(self):
        # Arrange
        step = mod.Step(cmd="vendor/bin/pint")
        # Act
        result = mod.available(step, "/p", deps(files={"/p/vendor/bin/pint"}))
        # Assert
        assert result is True

    def test_probe_must_succeed(self):
        # Arrange
        step = mod.Step(kind="Lint", cmd="dotnet", probe=("csharpier", "--version"))
        failing = deps(which={"dotnet"}, run=lambda *_a, **_k: Result(1))
        passing = deps(which={"dotnet"}, run=lambda *_a, **_k: Result(0))
        # Act
        results = (mod.available(step, "/p", failing), mod.available(step, "/p", passing))
        # Assert
        assert results == (False, True)


class TestResolveStep:
    def test_returns_a_plain_entry_when_available(self):
        # Arrange
        entry = mod.Step(kind="Lint", cmd="a")
        # Act
        result = mod.resolve_step(entry, "/p", deps(which={"a"}))
        # Assert
        assert result is entry

    def test_returns_the_first_available_alt_candidate(self):
        # Arrange
        first, second = mod.Step(cmd="a"), mod.Step(cmd="b")
        entry = mod.Step(kind="Format", alt=(first, second))
        # Act
        result = mod.resolve_step(entry, "/p", deps(which={"b"}))
        # Assert
        assert result is second

    def test_is_none_when_a_plain_entry_is_unavailable(self):
        # Arrange / Act
        result = mod.resolve_step(mod.Step(cmd="a"), "/p", deps())
        # Assert
        assert result is None

    def test_is_none_when_no_alt_candidate_is_available(self):
        # Arrange
        entry = mod.Step(alt=(mod.Step(cmd="a"), mod.Step(cmd="b")))
        # Act
        result = mod.resolve_step(entry, "/p", deps())
        # Assert
        assert result is None


class TestStepCommand:
    def test_appends_the_targets_to_the_args(self):
        # Arrange
        step = mod.Step(cmd="yamlfmt", args=("-x",))
        # Act
        result = mod.step_command(step, ["a.yml", "b.yml"])
        # Assert
        assert result == ("yamlfmt", ["-x", "a.yml", "b.yml"])

    def test_substitutes_file_with_the_first_target(self):
        # Arrange
        step = mod.Step(cmd="xmllint", args=("--format", mod.FILE, "--output", mod.FILE))
        # Act
        result = mod.step_command(step, ["a.xml", "b.xml"])
        # Assert
        assert result == ("xmllint", ["--format", "a.xml", "--output", "a.xml"])

    def test_wraps_an_npx_step(self):
        # Arrange
        step = mod.Step(cmd="prettier", args=("-w",), npx=True)
        # Act
        result = mod.step_command(step, ["a.md"])
        # Assert
        assert result == ("npx", ["--no-install", "prettier", "-w", "a.md"])

    def test_puts_extra_args_after_the_step_args(self):
        # Arrange
        step = mod.Step(cmd="yamllint", args=("-a",))
        # Act
        result = mod.step_command(step, ["x"], ("--strict",))
        # Assert
        assert result == ("yamllint", ["-a", "--strict", "x"])


class TestWriteStdout:
    def test_writes_a_temp_file_then_renames_it_over_the_target(self):
        # Arrange
        calls = []
        d = deps()
        d.pid = 7
        d.write_bytes = lambda p, data: calls.append(("write", p, data))
        d.rename = lambda a, b: calls.append(("rename", a, b))
        # Act
        mod.write_stdout("/p/a.xml", b"<a/>", d)
        # Assert
        assert calls == [("write", "/p/a.xml.7.tmp", b"<a/>"), ("rename", "/p/a.xml.7.tmp", "/p/a.xml")]

    def test_does_not_rename_when_the_write_fails(self):
        # Arrange
        renames = []
        d = deps()

        def full(_p, _data):
            raise OSError("disk full")

        d.write_bytes = full
        d.rename = lambda a, b: renames.append((a, b))
        # Act
        with pytest.raises(OSError, match="disk full"):
            mod.write_stdout("/p/a", b"x", d)
        # Assert
        assert renames == []


class TestFailureText:
    def test_shows_the_command_line_and_its_stdout_and_stderr(self):
        # Arrange
        result = Result(1, b"out\n", b"err\n")
        # Act
        text = mod.failure_text("yamllint", ["a.yml"], result, mod.Step(cmd="yamllint"))
        # Assert
        assert text == "$ yamllint a.yml\nout\n\nerr"

    def test_includes_the_spawn_error_message(self):
        # Arrange
        result = Result(None, error=FileNotFoundError("no such tool"))
        # Act
        text = mod.failure_text("x", [], result, mod.Step(cmd="x"))
        # Assert
        assert text.endswith("no such tool")

    def test_drops_stdout_for_a_stdout_writing_step(self):
        # Arrange
        result = Result(1, b"<formatted/>", b"bad")
        # Act
        text = mod.failure_text("xmlstarlet", ["fo"], result, mod.Step(cmd="xmlstarlet", stdout=True))
        # Assert
        assert text == "$ xmlstarlet fo\nbad"

    def test_leaves_an_empty_body_when_there_is_no_output(self):
        # Arrange / Act
        text = mod.failure_text("x", [], Result(1), mod.Step(cmd="x"))
        # Assert
        assert text == "$ x\n"
