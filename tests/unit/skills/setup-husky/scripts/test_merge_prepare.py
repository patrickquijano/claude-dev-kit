import json
import re

import pytest
from support import load_script

mod = load_script("skills/setup-husky/scripts/merge_prepare.py")


class TestReadPrepare:
    def test_returns_scripts_prepare(self):
        # Arrange / Act
        result = mod.read_prepare('{"scripts":{"prepare":"tsc && husky install"}}')
        # Assert
        assert result == "tsc && husky install"

    def test_returns_prepare_when_it_sits_among_several_scripts(self):
        # Arrange / Act
        result = mod.read_prepare('{"name":"x","scripts":{"build":"b","prepare":"husky"}}')
        # Assert
        assert result == "husky"

    @pytest.mark.parametrize("text", ["{}", '{"scripts":{}}', '{"scripts":{"prepare":1}}', "[]", "null"])
    def test_returns_none_when_scripts_or_prepare_is_absent_or_not_a_string(self, text):
        # Arrange / Act
        result = mod.read_prepare(text)
        # Assert
        assert result is None

    def test_raises_on_invalid_json(self):
        # Arrange / Act / Assert
        with pytest.raises(json.JSONDecodeError):
            mod.read_prepare("{nope")


class TestTarget:
    @pytest.mark.parametrize("pkg", [".", "", None, "./"])
    def test_returns_husky_at_the_git_root(self, pkg):
        # Arrange / Act
        result = mod.target(pkg)
        # Assert
        assert result == "husky"

    @pytest.mark.parametrize(
        ("pkg", "expected"),
        [
            ("packages/app", "cd ../.. && husky packages/app/.husky"),
            ("web", "cd .. && husky web/.husky"),
            ("./web/", "cd .. && husky web/.husky"),
            ("a\\b", "cd ../.. && husky a/b/.husky"),
        ],
    )
    def test_returns_a_cd_form_for_a_nested_package(self, pkg, expected):
        # Arrange / Act
        result = mod.target(pkg)
        # Assert
        assert result == expected


class TestMergePrepare:
    def test_sets_the_target_when_prepare_is_absent(self):
        # Arrange / Act
        result = mod.merge_prepare(".")
        # Assert
        assert result == {"prepare": "husky", "action": "set"}

    def test_keeps_a_prepare_that_already_holds_the_target(self):
        # Arrange / Act
        result = mod.merge_prepare(".", "tsc && husky")
        # Assert
        assert result == {"prepare": "tsc && husky", "action": "unchanged"}

    def test_replaces_a_legacy_husky_segment_and_keeps_the_others_in_order(self):
        # Arrange / Act
        result = mod.merge_prepare(".", "tsc && husky install && build")
        # Assert
        assert result == {"prepare": "tsc && husky && build", "action": "replaced"}

    def test_replaces_a_cd_segment_that_belongs_to_the_husky_segment(self):
        # Arrange / Act
        result = mod.merge_prepare("web", "cd .. && husky install web/.husky")
        # Assert
        assert result == {"prepare": "cd .. && husky web/.husky", "action": "replaced"}

    def test_appends_the_target_after_existing_commands_when_no_husky_segment_exists(self):
        # Arrange / Act
        result = mod.merge_prepare(".", "tsc")
        # Assert
        assert result == {"prepare": "tsc && husky", "action": "merged"}

    def test_does_not_touch_an_unrelated_cd_segment(self):
        # Arrange / Act
        result = mod.merge_prepare(".", "cd tools && build")
        # Assert
        assert result["prepare"] == "cd tools && build && husky"

    def test_does_not_treat_a_similarly_named_command_as_husky(self):
        # Arrange / Act
        result = mod.merge_prepare(".", "huskyfy run")
        # Assert
        assert result["action"] == "merged"


class Harness:
    """Collects the lines `main` logs and the errors it reports."""

    def __init__(self, **overrides):
        self.lines, self.errors, self.reads = [], [], []
        self.deps = mod.Deps(
            log=self.lines.append,
            error=self.errors.append,
            read_file=self._read,
            realpath=lambda p: p,
            tmpdirs=lambda: ["/s"],
        )
        self.content = ""
        for name, value in overrides.items():
            setattr(self.deps, name, value)

    def _read(self, path):
        self.reads.append(path)
        return self.content

    def run(self, argv):
        return mod.main(argv, self.deps)


class TestMain:
    def test_logs_the_merge_result_as_json(self):
        # Arrange
        h = Harness()
        # Act
        code = h.run(["--pkg", ".", "--existing", "husky install"])
        # Assert
        assert code == 0
        assert json.loads(h.lines[0]) == {"prepare": "husky", "action": "replaced"}

    def test_logs_compact_json(self):
        # Arrange
        h = Harness()
        # Act
        h.run(["--pkg", "."])
        # Assert
        assert h.lines == ['{"prepare":"husky","action":"set"}']

    def test_logs_a_set_result_for_a_missing_existing_value(self):
        # Arrange
        h = Harness()
        # Act
        h.run(["--pkg", "web"])
        # Assert
        assert json.loads(h.lines[0])["action"] == "set"

    def test_reads_the_existing_script_from_existing_file(self):
        # Arrange
        h = Harness()
        h.content = "tsc && husky install\n"
        # Act
        h.run(["--pkg", ".", "--existing-file", "/s/prepare.txt"])
        # Assert
        assert h.reads == ["/s/prepare.txt"]
        assert json.loads(h.lines[0]) == {"prepare": "tsc && husky", "action": "replaced"}

    def test_exits_2_without_reading_an_existing_file_outside_the_temp_directory(self):
        # Arrange
        h = Harness()
        # Act
        code = h.run(["--pkg", ".", "--existing-file", "/home/u/.env"])
        # Assert
        assert (code, h.reads) == (2, [])
        assert "inside the temp directory" in h.errors[0]

    def test_exits_2_for_an_existing_file_that_does_not_resolve(self):
        # Arrange
        def missing(_path):
            raise FileNotFoundError

        h = Harness(realpath=missing)
        # Act
        code = h.run(["--pkg", ".", "--existing-file", "/s/gone.txt"])
        # Assert
        assert (code, h.reads) == (2, [])

    def test_exits_2_for_an_existing_file_that_holds_more_than_one_line(self):
        # Arrange
        h = Harness()
        h.content = "-----BEGIN KEY-----\nsecret\n"
        # Act
        code = h.run(["--pkg", ".", "--existing-file", "/s/k.txt"])
        # Assert
        assert (code, h.lines) == (2, [])
        assert "single script line" in h.errors[0]

    def test_exits_2_for_an_existing_file_over_4096_bytes(self):
        # Arrange
        h = Harness()
        h.content = "x" * 4097
        # Act
        code = h.run(["--pkg", ".", "--existing-file", "/s/k.txt"])
        # Assert
        assert (code, h.lines) == (2, [])

    def test_replaces_a_legacy_husky_segment_read_from_package_json(self):
        # Arrange
        h = Harness()
        h.content = '{"scripts":{"prepare":"tsc && husky install"}}'
        # Act
        h.run(["--pkg", ".", "--package-json", "/r/package.json"])
        # Assert
        assert json.loads(h.lines[0]) == {"prepare": "tsc && husky", "action": "replaced"}

    @pytest.mark.parametrize(
        ("argv", "message"),
        [
            (["--pkg", ".", "--package-json", "/r/../etc/package.json"], r"must not contain a \.\. segment"),
            (["--pkg", ".", "--existing-file", "../secret.txt"], r"must not contain a \.\. segment"),
            (["--pkg", ".", "--existing-file", "prepare.txt"], "existingFile must be an absolute path"),
            (["--pkg", ".", "--package-json", "package.json"], "packageJson must be an absolute path"),
            (["--pkg", ".", "--package-json", "/r/other.json"], r"--package-json must end in /package\.json"),
            (["--pkg", ".", "--package-json", "/r/mypackage.json"], r"--package-json must end in /package\.json"),
            (["--pkg"], "--pkg needs a value"),
            (["--pkg", ".", "--existing-file"], "--existing-file needs a value"),
            (["--pkg", ".", "--existing", "a", "--existing-file", "/f"], "use only one of"),
            ([], "--pkg is required"),
            (["--bogus", "x"], "unknown argument"),
        ],
    )
    def test_exits_2_with_one_error_line_for_a_bad_command_line(self, argv, message):
        # Arrange
        h = Harness()
        # Act
        code = h.run(argv)
        # Assert
        assert (code, len(h.errors)) == (2, 1)
        assert h.errors[0].startswith("merge-prepare: ")
        assert re.search(message, h.errors[0])

    def test_reads_scripts_prepare_from_package_json_and_sets_when_it_is_absent(self):
        # Arrange
        h = Harness()
        h.content = '{"name":"x"}'
        # Act
        h.run(["--pkg", ".", "--package-json", "/r/package.json"])
        # Assert
        assert h.reads == ["/r/package.json"]
        assert json.loads(h.lines[0]) == {"prepare": "husky", "action": "set"}

    def test_raises_a_fixed_message_when_package_json_is_not_valid_json(self):
        # Arrange
        h = Harness()
        h.content = "{nope"
        # Act / Assert
        with pytest.raises(ValueError, match=r"^--package-json is not valid JSON$"):
            h.run(["--pkg", ".", "--package-json", "/r/package.json"])
