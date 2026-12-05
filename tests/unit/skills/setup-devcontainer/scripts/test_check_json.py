import pytest
from support import load_script

mod = load_script("skills/setup-devcontainer/scripts/check_json.py")


class TestIsSafePath:
    @pytest.mark.parametrize(
        "path", ["/a/.devcontainer/devcontainer.json", "/x/my-repo_1/a.json", "/a/..x.json", "/a/b..c/d.json"]
    )
    def test_accepts_an_absolute_path_of_safe_characters(self, path):
        # Arrange / Act
        result = mod.is_safe_path(path)
        # Assert
        assert result is True

    @pytest.mark.parametrize("path", ["a/b.json", "/a/../b.json", "/a/b;rm", "/a/'b", "/a b", "/a$b", "/a/b\n"])
    def test_rejects_relative_dotdot_and_metacharacter_paths(self, path):
        # Arrange / Act
        result = mod.is_safe_path(path)
        # Assert
        assert result is False


class TestIsInside:
    @pytest.mark.parametrize(
        ("root", "target"),
        [
            ("/a", "/a/b.json"),
            ("/a", "/a/.devcontainer/devcontainer.json"),
            ("/a", "/a/..x.json"),
            ("/a", "/a/..x/y.json"),
        ],
    )
    def test_accepts_a_path_below_the_root(self, root, target):
        # Arrange / Act
        result = mod.is_inside(root, target)
        # Assert
        assert result is True

    @pytest.mark.parametrize(
        ("root", "target"), [("/a", "/a"), ("/a", "/b/c.json"), ("/a", "/ab/c.json"), ("/a/b", "/a/c")]
    )
    def test_rejects_the_root_itself_and_paths_outside_it(self, root, target):
        # Arrange / Act
        result = mod.is_inside(root, target)
        # Assert
        assert result is False


def run(argv, text='{"name":"x"}', realpath=None, env=None, cwd="/elsewhere"):
    errors = []
    reads = []

    def read_file(path):
        reads.append(path)
        if isinstance(text, Exception):
            raise text
        return text

    deps = mod.Deps(
        read_file=read_file,
        realpath=realpath or (lambda p: p),
        env={"CLAUDE_PROJECT_DIR": "/a"} if env is None else env,
        cwd=lambda: cwd,
        error=errors.append,
    )
    code = mod.main(argv, deps)
    return code, errors, reads


class TestMain:
    def test_exits_2_with_one_line_and_no_read_when_the_real_path_is_outside_the_project(self):
        # Arrange
        def realpath(p):
            return "/etc/secret.json" if p == "/a/link.json" else p

        # Act
        code, errors, reads = run(["/a/link.json"], realpath=realpath)
        # Assert
        assert (code, len(errors), reads) == (2, 1, [])

    def test_exits_2_for_a_path_outside_claude_project_dir(self):
        # Arrange / Act
        code, _errors, reads = run(["/b/c.json"])
        # Assert
        assert (code, reads) == (2, [])

    def test_falls_back_to_the_working_directory_when_claude_project_dir_is_unset(self):
        # Arrange / Act
        inside = run(["/w/x.json"], env={}, cwd="/w")
        outside = run(["/a/x.json"], env={}, cwd="/w")
        # Assert
        assert (inside[0], outside[0]) == (0, 2)

    def test_keeps_the_lexical_path_when_only_the_leaf_is_missing(self):
        # Arrange
        def realpath(p):
            if p == "/a/b.json":
                raise FileNotFoundError(p)
            return p

        # Act
        code, _errors, reads = run(["/a/b.json"], realpath=realpath)
        # Assert
        assert (code, reads) == (0, ["/a/b.json"])

    def test_reads_the_resolved_path_for_a_missing_leaf_under_a_symlinked_parent(self):
        # Arrange
        def realpath(p):
            if p == "/a/link/b.json":
                raise FileNotFoundError(p)
            return "/a/real" if p == "/a/link" else p

        # Act
        code, _errors, reads = run(["/a/link/b.json"], realpath=realpath)
        # Assert
        assert (code, reads) == (0, ["/a/real/b.json"])

    def test_exits_2_with_no_read_for_a_missing_leaf_under_a_parent_that_resolves_outside(self):
        # Arrange
        def realpath(p):
            if p == "/a/link/b.json":
                raise FileNotFoundError(p)
            return "/etc" if p == "/a/link" else p

        # Act
        code, errors, reads = run(["/a/link/b.json"], realpath=realpath)
        # Assert
        assert (code, len(errors), reads) == (2, 1, [])

    def test_exits_2_with_one_line_and_no_read_when_the_project_directory_is_missing(self):
        # Arrange
        def realpath(p):
            if p == "/a":
                raise FileNotFoundError(p)
            return p

        # Act
        code, errors, reads = run(["/a/b.json"], realpath=realpath)
        # Assert
        assert (code, errors, reads) == (2, ["check-json: project directory not found"], [])

    def test_rethrows_a_project_directory_failure_that_is_not_a_missing_path(self):
        # Arrange
        def realpath(p):
            if p == "/a":
                raise PermissionError("EACCES")
            return p

        # Act / Assert
        with pytest.raises(PermissionError):
            run(["/a/b.json"], realpath=realpath)

    def test_rethrows_a_realpath_failure_that_is_not_a_missing_path(self):
        # Arrange
        def realpath(p):
            if p == "/a/b.json":
                raise PermissionError("EACCES")
            return p

        # Act / Assert
        with pytest.raises(PermissionError):
            run(["/a/b.json"], realpath=realpath)

    def test_exits_0_with_no_output_for_valid_json(self):
        # Arrange / Act
        code, errors, reads = run(["/a/devcontainer.json"])
        # Assert
        assert (code, errors, reads) == (0, [], ["/a/devcontainer.json"])

    def test_exits_0_for_a_json_array(self):
        # Arrange / Act
        code, errors, _reads = run(["/a/b.json"], text="[1, 2]")
        # Assert
        assert (code, errors) == (0, [])

    def test_exits_1_with_one_line_and_no_contents_for_invalid_json(self):
        # Arrange / Act
        code, errors, _reads = run(["/a/b.json"], text='{"secret": oops,}')
        # Assert
        assert (code, len(errors), "/a/b.json" in errors[0], "secret" in errors[0]) == (1, 1, True, False)

    @pytest.mark.parametrize("text", ["", "NaN", "[Infinity]", "{'a': 1}", "﻿{}"])
    def test_exits_1_for_an_empty_file_and_for_text_javascript_would_reject(self, text):
        # Arrange / Act
        code, errors, _reads = run(["/a/b.json"], text=text)
        # Assert
        assert (code, len(errors)) == (1, 1)

    @pytest.mark.parametrize("argv", [[], ["a/b.json"], ["/a/../b.json"], ["/a", "/b"], ["--x"]])
    def test_exits_2_with_one_usage_line_and_no_read_on_a_missing_relative_or_dotdot_path(self, argv):
        # Arrange / Act
        code, errors, reads = run(argv)
        # Assert
        assert (code, len(errors), errors[0].startswith("usage:"), reads) == (2, 1, True, [])

    def test_rethrows_a_read_failure_that_is_not_a_parse_error(self):
        # Arrange
        failure = FileNotFoundError("ENOENT")
        # Act / Assert
        with pytest.raises(FileNotFoundError):
            run(["/a/b.json"], text=failure)
