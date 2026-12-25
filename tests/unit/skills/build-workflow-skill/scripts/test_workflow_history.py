import json
import os
import sys
import time

import pytest
from support import load_script

mod = load_script("skills/build-workflow-skill/scripts/workflow_history.py")

HOME = "/home/dev"
CWD = "/work/app"
PROJECTS = os.path.join(HOME, ".claude", "projects")
FOLDER = os.path.join(PROJECTS, "-work-app")


def user(text, **extra):
    return {"type": "user", "message": {"content": text}, **extra}


def tool(name, payload, **extra):
    block = {"type": "tool_use", "name": name, "input": payload}
    return {"type": "assistant", "message": {"content": [block]}, **extra}


def bash(command, **extra):
    return tool("Bash", {"command": command}, **extra)


def say(text, **extra):
    return {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}, **extra}


def slash(name, args="", **extra):
    return user(f"<command-name>/{name}</command-name><command-args>{args}</command-args>", **extra)


def jsonl(*records):
    return [json.dumps(record) + "\n" for record in records]


def transcript(sid, folder=FOLDER):
    return os.path.join(folder, f"{sid}.jsonl")


def make_deps(files=None, existing=(), env=None, cwd=CWD, links=None):
    """Build stubbed deps over an in-memory `path -> lines` table, plus what they printed and read."""
    files = files or {}
    links = links or {}
    out, err, reads = [], [], []

    def exists(path):
        return path in existing or any(name == path or name.startswith(path + os.sep) for name in files)

    def list_dir(folder):
        prefix = folder + os.sep
        return list({name[len(prefix) :].split(os.sep)[0] for name in files if name.startswith(prefix)})

    def read_lines(path):
        reads.append(path)
        if path not in files:
            raise FileNotFoundError(path)
        return iter(files[path])

    deps = mod.Deps(
        env=env or {},
        cwd=lambda: cwd,
        home=lambda: HOME,
        exists=exists,
        list_dir=list_dir,
        realpath=lambda path: links.get(path, path),
        samefile=lambda first, second: first == second,
        read_lines=read_lines,
        log=out.append,
        error=err.append,
    )
    return deps, out, err, reads


def session(sid, *records):
    return mod.parse_session(sid, jsonl(*records))


def two_step_records(stamp):
    return [
        user("please check", timestamp=stamp),
        bash("pytest -q", timestamp=stamp),
        tool("Edit", {"file_path": "a.py"}, timestamp=stamp),
    ]


def two_sessions():
    return {
        transcript("old"): jsonl(*two_step_records("2026-01-01T00:00:00Z")),
        transcript("new"): jsonl(*two_step_records("2026-02-01T00:00:00Z")),
    }


class TestRealDeps:
    def test_wires_the_process_environment(self):
        # Arrange / Act
        deps = mod.real_deps()
        # Assert
        assert deps.env is os.environ

    def test_wires_the_standard_library_path_functions(self):
        # Arrange / Act
        deps = mod.real_deps()
        # Assert
        assert (deps.exists, deps.list_dir, deps.realpath) == (os.path.exists, os.listdir, os.path.realpath)

    def test_error_lines_stay_off_stdout(self, capsys):
        # Arrange
        deps = mod.real_deps()
        # Act
        deps.error("boom")
        # Assert
        assert capsys.readouterr() == ("", "boom\n")

    def test_log_lines_stay_off_stderr(self, capsys):
        # Arrange
        deps = mod.real_deps()
        # Act
        deps.log("fine")
        # Assert
        assert capsys.readouterr() == ("fine\n", "")


class TestFolderName:
    @pytest.mark.parametrize("cwd", ["abc123", "A1"])
    def test_keeps_ascii_letters_and_digits(self, cwd):
        # Arrange / Act
        result = mod.folder_name(cwd)
        # Assert
        assert result == cwd

    @pytest.mark.parametrize(
        ("cwd", "name"),
        [
            ("/work/app", "-work-app"),
            ("/a/my_app.v2", "-a-my-app-v2"),
            ("/a/caf\u00e9 x", "-a-caf--x"),
        ],
    )
    def test_turns_every_other_character_into_a_dash(self, cwd, name):
        # Arrange / Act
        result = mod.folder_name(cwd)
        # Assert
        assert result == name


class TestOverrideName:
    @pytest.mark.parametrize("name", ["my_app", "A-1"])
    def test_returns_the_name_beside_a_custom_config_dir(self, name):
        # Arrange
        env = {"CLAUDE_CONFIG_DIR": "/c", "CLAUDE_CODE_PROJECT_DIR_NAME": name}
        # Act
        result = mod.override_name(env)
        # Assert
        assert result == name

    @pytest.mark.parametrize(
        "env",
        [
            {"CLAUDE_CODE_PROJECT_DIR_NAME": "my_app"},
            {"CLAUDE_CONFIG_DIR": "/c"},
            {"CLAUDE_CONFIG_DIR": "/c", "CLAUDE_CODE_PROJECT_DIR_NAME": "../x"},
            {"CLAUDE_CONFIG_DIR": "/c", "CLAUDE_CODE_PROJECT_DIR_NAME": "a" * 65},
        ],
    )
    def test_returns_none_without_a_config_dir_or_a_safe_name(self, env):
        # Arrange / Act
        result = mod.override_name(env)
        # Assert
        assert result is None


class TestSearchDirs:
    @pytest.mark.parametrize(
        ("cwd", "expected"),
        [("/r/a/b", ["/r/a/b", "/r/a", "/r"]), ("/r", ["/r"])],
    )
    def test_lists_up_to_the_git_root_and_never_above(self, cwd, expected):
        # Arrange
        existing = {os.path.join("/r", ".git"), os.path.join("/", ".git")}
        # Act
        result = mod.search_dirs(cwd, existing.__contains__)
        # Assert
        assert result == expected

    @pytest.mark.parametrize("cwd", ["/r/a/b", "/"])
    def test_lists_only_the_cwd_without_a_git_root(self, cwd):
        # Arrange / Act
        result = mod.search_dirs(cwd, lambda _path: False)
        # Assert
        assert result == [cwd]


class TestParseLine:
    @pytest.mark.parametrize(("line", "value"), [('{"a": 1}', {"a": 1}), ("{}\n", {})])
    def test_returns_an_object(self, line, value):
        # Arrange / Act
        result = mod.parse_line(line)
        # Assert
        assert result == value

    @pytest.mark.parametrize("line", ["not json", "[1, 2]", "7", '{"a": '])
    def test_returns_none_for_anything_else(self, line):
        # Arrange / Act
        result = mod.parse_line(line)
        # Assert
        assert result is None


class TestIsRecognized:
    @pytest.mark.parametrize("record", [user("hi"), say("ok")])
    def test_accepts_a_user_or_assistant_message(self, record):
        # Arrange / Act
        result = mod.is_recognized(record)
        # Assert
        assert result is True

    @pytest.mark.parametrize("record", [{"type": "summary", "message": {}}, {"type": "user", "message": "hi"}, {}])
    def test_rejects_another_shape(self, record):
        # Arrange / Act
        result = mod.is_recognized(record)
        # Assert
        assert result is False


class TestCommandOf:
    @pytest.mark.parametrize(
        ("record", "expected"),
        [
            (slash("deploy", "prod now"), ("deploy", "prod now")),
            (user("<command-message>x</command-message>\n<command-name>/cdk:build</command-name>"), ("cdk:build", "")),
            (slash("deploy", origin={"kind": "human"}), ("deploy", "")),
        ],
    )
    def test_reads_a_typed_slash_command(self, record, expected):
        # Arrange / Act
        result = mod.command_of(record)
        # Assert
        assert result == expected

    @pytest.mark.parametrize(
        "record",
        [
            user("run <command-name>/deploy</command-name>"),
            slash("deploy", isMeta=True),
            slash("deploy", origin={"kind": "peer"}),
            user([{"type": "text", "text": "<command-name>/deploy</command-name>"}]),
            user("<command-message>no name</command-message>"),
            say("<command-name>/deploy</command-name>"),
        ],
    )
    def test_returns_none_otherwise(self, record):
        # Arrange / Act
        result = mod.command_of(record)
        # Assert
        assert result is None


def first_program(command):
    return next(iter(mod.programs_of(command)), None)


class TestProgramOf:
    @pytest.mark.parametrize(
        ("command", "program"),
        [
            ("pytest -q", "$pytest"),
            ("cd src && pytest -q", "$pytest"),
            ("export A=1 ; ruff check .", "$ruff"),
            ("FOO=1 BAR+=2 npm test", "$npm:test"),
            ("/usr/local/bin/ruff check", "$ruff"),
            ("cd src\nmake build", "$make:build"),
        ],
    )
    def test_names_the_program_past_assignments_and_setup(self, command, program):
        # Arrange / Act
        result = first_program(command)
        # Assert
        assert result == program

    @pytest.mark.parametrize(
        "command",
        [
            "",
            "cd src",
            "export A=1",
            "A=$(cat f) deploy",
            "A=`cat f` deploy",
            '"unbalanced',
            "sk-" + "abcdef123456 run",
        ],
    )
    def test_returns_none_when_no_safe_name_is_found(self, command):
        # Arrange / Act
        result = first_program(command)
        # Assert
        assert result is None


class TestValidStep:
    @pytest.mark.parametrize("name", ["Edit", "$pytest", "cdk:build-skill", "a" * 64])
    def test_accepts_a_safe_name(self, name):
        # Arrange / Act
        result = mod.valid_step(name)
        # Assert
        assert result is True

    @pytest.mark.parametrize("name", ["", "has space", "-x", "a;b", "a" * 65])
    def test_rejects_an_unsafe_name(self, name):
        # Arrange / Act
        result = mod.valid_step(name)
        # Assert
        assert result is False


class TestEntryCalls:
    @pytest.mark.parametrize(
        ("record", "expected"),
        [
            (bash("pytest -q"), [("$pytest", False)]),
            (tool("Skill", {"skill": "/cdk:build"}), [("cdk:build", True)]),
            (tool("Edit", {"file_path": "a.py"}), [("Edit", False)]),
            (slash("deploy"), [("deploy", True)]),
        ],
    )
    def test_returns_the_steps_of_an_entry(self, record, expected):
        # Arrange / Act
        result = mod.entry_calls(record)
        # Assert
        assert [(call.name, call.is_skill) for call in result] == expected

    @pytest.mark.parametrize(
        "record",
        [
            bash("pytest", isSidechain=True),
            slash("clear"),
            slash("model", "opus"),
            tool("Read", {"file_path": "a.py"}),
            tool("Grep", {"pattern": "x"}),
            bash("cat a.py"),
            bash("ls -la"),
            bash("cd src"),
            tool("Skill", {}),
            say("no tools"),
            user("plain prompt"),
        ],
    )
    def test_drops_what_is_not_a_step(self, record):
        # Arrange / Act
        result = mod.entry_calls(record)
        # Assert
        assert result == []


class TestCollapse:
    def test_merges_equal_neighbours_and_keeps_the_skill_flag(self):
        # Arrange
        calls = [(1, mod.Call("a", False, None)), (4, mod.Call("a", True, None))]
        # Act
        result = mod.collapse(calls)
        # Assert
        assert result == [mod.Step("a", True, 1, 4)]

    def test_keeps_different_names_apart(self):
        # Arrange
        calls = [(1, mod.Call("a", False, None)), (2, mod.Call("b", False, None))]
        # Act
        result = mod.collapse(calls)
        # Assert
        assert result == [mod.Step("a", False, 1, 1), mod.Step("b", False, 2, 2)]

    def test_does_not_merge_equal_names_that_are_not_neighbours(self):
        # Arrange
        calls = [(n, mod.Call(name, False, None)) for n, name in enumerate(["a", "b", "a"], 1)]
        # Act
        result = mod.collapse(calls)
        # Assert
        assert [step.name for step in result] == ["a", "b", "a"]

    def test_returns_nothing_for_no_calls(self):
        # Arrange / Act
        result = mod.collapse([])
        # Assert
        assert result == []


class TestParseSession:
    @pytest.mark.parametrize(
        "restart",
        [
            user("done", origin={"kind": "peer"}),
            user("<task-notification>x</task-notification>", origin={"kind": "task-notification"}),
        ],
    )
    def test_skill_stays_running_after_a_turn_restart(self, restart):
        # Arrange
        lines = jsonl(slash("deploy"), restart, bash("pytest"))
        # Act
        result = mod.parse_session("s", lines)
        # Assert
        assert [step.name for step in result.steps] == ["deploy"]

    @pytest.mark.parametrize(
        "ending",
        [user("now test it"), user("continue", origin={"kind": "auto-continuation"})],
    )
    def test_skill_ends_at_a_typed_prompt_or_auto_continuation(self, ending):
        # Arrange
        lines = jsonl(slash("deploy"), ending, bash("pytest"))
        # Act
        result = mod.parse_session("s", lines)
        # Assert
        assert [step.name for step in result.steps] == ["deploy", "$pytest"]

    def test_does_not_count_calls_inside_a_skill_tool_run(self):
        # Arrange
        lines = jsonl(
            tool("Skill", {"skill": "cdk:build"}),
            bash("pytest", attributionSkill="cdk:build"),
            user("done", origin={"kind": "peer"}),
            bash("ruff check"),
        )
        # Act
        result = mod.parse_session("s", lines)
        # Assert
        assert [step.name for step in result.steps] == ["cdk:build"]

    @pytest.mark.parametrize(
        "first",
        [slash("clear"), bash("make", attributionSkill="x", isSidechain=True)],
    )
    def test_a_builtin_command_or_a_sidechain_starts_no_skill(self, first):
        # Arrange
        lines = jsonl(first, bash("ruff check"))
        # Act
        result = mod.parse_session("s", lines)
        # Assert
        assert [step.name for step in result.steps] == ["$ruff"]

    def test_counts_bad_lines_and_keeps_the_time_range(self):
        # Arrange
        stamped = jsonl(user("b", timestamp="2026-02-01T00:00:00Z"), user("a", timestamp="2026-01-01T00:00:00Z"))
        lines = ["not json\n", "\n", "[1]\n", *stamped]
        # Act
        result = mod.parse_session("s", lines)
        # Assert
        assert (result.skipped, result.recognized, result.first, result.last) == (
            2,
            True,
            "2026-01-01T00:00:00Z",
            "2026-02-01T00:00:00Z",
        )

    def test_ignores_a_bad_timestamp_and_an_unknown_shape(self):
        # Arrange
        lines = jsonl({"type": "other", "timestamp": "yesterday"})
        # Act
        result = mod.parse_session("s", lines)
        # Assert
        assert (result.steps, result.recognized, result.first, result.last) == ([], False, None, None)


class TestFindSequences:
    def test_drops_a_part_with_the_same_session_set(self):
        # Arrange
        sessions = {"s1": ["a", "b", "c"], "s2": ["a", "b", "c"]}
        # Act
        result = mod.find_sequences(sessions, 2)
        # Assert
        assert result == {("a", "b", "c"): {"s1", "s2"}}

    def test_keeps_a_part_seen_in_more_sessions(self):
        # Arrange
        sessions = {"s1": ["a", "b", "c"], "s2": ["a", "b", "c"], "s3": ["a", "b"]}
        # Act
        result = mod.find_sequences(sessions, 2)
        # Assert
        assert result == {("a", "b", "c"): {"s1", "s2"}, ("a", "b"): {"s1", "s2", "s3"}}

    def test_drops_a_part_when_the_sequence_between_it_and_the_longer_one_was_seen_more(self):
        # Arrange: a fork copied `a b` and then ran its own `c`, so `a b c` has one more session than its parts.
        sessions = {"s": ["a", "b", "c", "d"], "fork": ["a", "b", "c"]}
        keys = {"s": ["1", "2", "3", "4"], "fork": ["1", "2", "5"]}
        # Act
        result = mod.find_sequences(sessions, 1, keys)
        # Assert
        assert result == {("a", "b", "c"): {"s", "fork"}, ("a", "b", "c", "d"): {"s"}}

    def test_stops_at_five_steps(self):
        # Arrange
        names = ["a", "b", "c", "d", "e", "f"]
        # Act
        result = mod.find_sequences({"s1": names, "s2": names}, 2)
        # Assert
        assert set(result) == {tuple(names[:5]), tuple(names[1:])}

    @pytest.mark.parametrize(
        "sessions",
        [{"s1": ["a", "b"], "s2": ["c", "d"]}, {"s1": ["a"], "s2": ["a"]}, {}],
    )
    def test_returns_nothing_below_the_minimums(self, sessions):
        # Arrange / Act
        result = mod.find_sequences(sessions, 2)
        # Assert
        assert result == {}


class TestHasStep:
    @pytest.mark.parametrize("step", ["Edit", "pytest", "$pytest"])
    def test_finds_a_step_with_or_without_the_dollar(self, step):
        # Arrange / Act
        result = mod.has_step(("$pytest", "Edit"), step)
        # Assert
        assert result is True

    @pytest.mark.parametrize("step", ["ruff", "edit", "pytes"])
    def test_misses_another_step(self, step):
        # Arrange / Act
        result = mod.has_step(("$pytest", "Edit"), step)
        # Assert
        assert result is False


class TestRank:
    def test_orders_by_skills_then_length(self):
        # Arrange
        sequences = {("a", "b"): {"1", "2"}, ("s", "b"): {"1"}, ("a", "b", "c"): {"1", "2"}}
        # Act
        result = mod.rank(sequences, {"s"})
        # Assert
        assert [item[0] for item in result] == [("s", "b"), ("a", "b", "c"), ("a", "b")]

    def test_orders_by_session_count_before_length(self):
        # Arrange
        sequences = {("a", "b", "c"): {"1"}, ("d", "e"): {"1", "2"}}
        # Act
        result = mod.rank(sequences, set())
        # Assert
        assert [item[0] for item in result] == [("d", "e"), ("a", "b", "c")]

    def test_drops_what_is_past_the_top_20(self):
        # Arrange
        sequences = {("a", f"b{n:02}"): {"1"} for n in range(25)}
        # Act
        result = mod.rank(sequences, set())
        # Assert
        assert (len(result), result[-1][0]) == (20, ("a", "b19"))

    def test_returns_nothing_for_no_sequences(self):
        # Arrange / Act
        result = mod.rank({}, {"s"})
        # Assert
        assert result == []


class TestRedact:
    @pytest.mark.parametrize(
        ("text", "secret"),
        [
            ("Authorization: Bearer abcdefgh12345678", "abcdefgh12345678"),
            ("token=abc123xyz", "abc123xyz"),
            ('API_KEY: "hunter2value"', "hunter2value"),
            ("mysql --password hunter2value", "hunter2value"),
            ("use sk-" + "abcdef123456", "abcdef123456"),
            ("use ghp_" + "a1b2c3d4e5f6", "a1b2c3d4e5f6"),
            ("jwt eyJ" + "hbGciOi.eyJzdWIiOi.c2lnbmF0", "c2lnbmF0"),
            ("https://dev:hunter2value@example.com/repo", "hunter2value"),
            ("mail dev.person@example.com today", "dev.person"),
            ("id " + "0123456789abcdef" * 2, "0123456789abcdef"),
            ("blob " + "XyZw1234" * 4, "XyZw1234"),
            ("-----BEGIN " + "RSA PRIVATE KEY-----\nMIIabc\n-----END RSA PRIVATE KEY-----", "MIIabc"),
            ("GH=gh" + "u_abcdEFGH12345678", "abcdEFGH12345678"),
            ("STRIPE=sk_" + "live_abcdEFGH12345678", "abcdEFGH12345678"),
            ("publish with np" + "m_" + "a1B2" * 7, "a1B2a1B2"),
            ("login h" + "f_" + "c3D4" * 8, "c3D4c3D4"),
            ("aws AS" + "IA" + "ABCD1234" * 2, "ABCD1234ABCD"),
            ("Authorization: token " + "abcdef123456", "abcdef123456"),
            ("Cookie: theme=dark; session=" + "s3cretvalue", "s3cretvalue"),
            ("docker login -u bob -p " + "hunter2value", "hunter2value"),
            ("mysql -u root -p" + "hunter2value app", "hunter2value"),
            ("PASSPHRASE=" + "hunter2value", "hunter2value"),
            ("aws_credentials=" + "hunter2value", "hunter2value"),
            ("-----BEGIN " + "RSA PRIVATE KEY-----\nMIIabc\nMIIdef", "MIIabc"),
            ("PASS=" + "hunter2value", "hunter2value"),
            ("Server=db;Pwd=" + "hunter2value;", "hunter2value"),
            ("sshpass -p " + "hunter2value ssh host", "hunter2value"),
            ("redis-cli -h db -a " + "hunter2value ping", "hunter2value"),
            ("curl -uadmin:" + "hunter2value https://a.test", "hunter2value"),
            ('curl -u"bob:my ' + 'hunter2value" x', "hunter2value"),
        ],
    )
    def test_replaces_a_secret_shaped_value(self, text, secret):
        # Arrange / Act
        result = mod.redact(text)
        # Assert
        assert secret not in result
        assert "<redacted>" in result

    @pytest.mark.parametrize(
        "text",
        [
            "pytest -q tests/unit",
            "the keyboard layout is fine",
            "commit deadbeef",
            "git log --oneline -5",
            "tests/unit/skills/build/scripts/helpers/case",
            "mkdir -p build/out",
            "docker run -p 8080:80 nginx",
            "mysql -h db -P 3306 app",
            "npm_config_registry is unset",
            "call hf_hub_download on the model",
            "bypass=true",
            "compass: north",
            "cpio --pass-through -v",
            "pwd: ~/src",
            "docker run -u1000:1000 img",
            "sort -u names.txt",
        ],
    )
    def test_leaves_ordinary_text_alone(self, text):
        # Arrange / Act
        result = mod.redact(text)
        # Assert
        assert result == text


class TestExcerpt:
    @pytest.mark.parametrize(
        ("text", "home", "expected"),
        [
            ("cat /home/dev/notes.txt", "/home/dev", "cat ~/notes.txt"),
            ("open C:/Users/dev/a", "C:\\Users\\dev", "open ~/a"),
            ("open C:\\Users\\dev\\a", "C:\\Users\\dev", "open ~\\a"),
            ("open C:\\\\Users\\\\dev\\\\a", "C:\\Users\\dev", "open ~\\\\a"),
            ("a\n\n  b", "/home/dev", "a b"),
        ],
    )
    def test_hides_home_and_collapses_space(self, text, home, expected):
        # Arrange / Act
        result = mod.excerpt(text, home)
        # Assert
        assert result == expected

    def test_cuts_to_300_characters(self):
        # Arrange
        text = "word " * 100
        # Act
        result = mod.excerpt(text, HOME)
        # Assert
        assert (len(result), result.endswith("...")) == (300, True)

    def test_redacts_before_it_cuts(self):
        # Arrange: cutting first would leave a run too short to be recognized
        text = "w " * 140 + "a" * 40
        # Act
        result = mod.excerpt(text, HOME)
        # Assert
        assert "aaaa" not in result
        assert "<redacted>" in result

    @pytest.mark.parametrize("home", ["/", ""])
    def test_does_not_replace_a_one_character_home(self, home):
        # Arrange / Act
        result = mod.excerpt("see /etc/hosts", home)
        # Assert
        assert result == "see /etc/hosts"


class TestPromptOf:
    @pytest.mark.parametrize(
        ("record", "text"),
        [
            (user("  fix it  "), "fix it"),
            (user([{"type": "text", "text": "a"}, {"type": "image"}, {"type": "text", "text": "b"}]), "a\nb"),
        ],
    )
    def test_returns_a_typed_prompt(self, record, text):
        # Arrange / Act
        result = mod.prompt_of(record)
        # Assert
        assert result == text

    @pytest.mark.parametrize(
        "record",
        [
            user("x", isMeta=True),
            user("x", isCompactSummary=True),
            user("x", origin={"kind": "peer"}),
            user("<local-command-stdout>ok</local-command-stdout>"),
            user("<task-notification>x</task-notification>"),
            user("[Request interrupted by user]"),
            user([{"type": "tool_result", "content": "x"}]),
            user("   "),
            say("x"),
        ],
    )
    def test_returns_none_for_anything_not_typed(self, record):
        # Arrange / Act
        result = mod.prompt_of(record)
        # Assert
        assert result is None


class TestEndsSkill:
    @pytest.mark.parametrize("record", [user("next"), user("go", origin={"kind": "auto-continuation"})])
    def test_ends_at_a_typed_prompt_or_auto_continuation(self, record):
        # Arrange / Act
        result = mod.ends_skill(record)
        # Assert
        assert result is True

    @pytest.mark.parametrize(
        "record",
        [
            user("x", origin={"kind": "peer"}),
            user("x", origin={"kind": "task-notification"}),
            user("x", origin={"kind": "auto-continuation"}, isSidechain=True),
            say("x"),
        ],
    )
    def test_does_not_end_at_anything_else(self, record):
        # Arrange / Act
        result = mod.ends_skill(record)
        # Assert
        assert result is False


class TestCallSummary:
    @pytest.mark.parametrize(
        ("payload", "text"),
        [("prod now", "prod now"), ({"command": "ls"}, "ls"), ({"skill": "x", "args": "a b"}, "a b")],
    )
    def test_prefers_the_command_or_arguments(self, payload, text):
        # Arrange
        call = mod.Call("x", False, payload)
        # Act
        result = mod.call_summary(call)
        # Assert
        assert result == text

    @pytest.mark.parametrize(
        ("payload", "text"),
        [({"file_path": "\u00e9"}, '{"file_path": "\u00e9"}'), ({"command": 1}, '{"command": 1}')],
    )
    def test_falls_back_to_the_json_of_the_input(self, payload, text):
        # Arrange
        call = mod.Call("x", False, payload)
        # Act
        result = mod.call_summary(call)
        # Assert
        assert result == text

    @pytest.mark.parametrize(
        "payload",
        [
            {"content": "x\n" + "AK" + "IA" + "ABCD1234" * 2},
            {"edits": [{"new_string": "x\t" + "AK" + "IA" + "ABCD1234" * 2}]},
        ],
    )
    def test_redacts_each_string_value_before_it_is_escaped(self, payload):
        # Arrange
        call = mod.Call("x", False, payload)
        # Act
        result = mod.call_summary(call)
        # Assert
        assert "ABCD1234" not in result
        assert "<redacted>" in result

    def test_hides_a_long_home_path_before_the_long_run_rule(self):
        # Arrange
        home = "/Users/Dev1abcdefghijklmnop"
        call = mod.Call("x", False, {"file_path": home + "/notes/dailylog"})
        # Act
        result = mod.call_summary(call, home)
        # Assert
        assert result == '{"file_path": "~/notes/dailylog"}'


STEPS = [mod.Step(name, False, line, line) for line, name in enumerate(["a", "b", "a", "b"], 1)]


class TestFindOccurrence:
    @pytest.mark.parametrize(("wanted", "lines"), [(["a", "b"], [1, 2]), (["b", "a"], [2, 3])])
    def test_returns_the_first_contiguous_run(self, wanted, lines):
        # Arrange / Act
        result = mod.find_occurrence(STEPS, wanted)
        # Assert
        assert [step.first for step in result] == lines

    @pytest.mark.parametrize("wanted", [["a", "a"], ["c"], ["a", "b", "a", "b", "a"]])
    def test_returns_none_without_a_run(self, wanted):
        # Arrange / Act
        result = mod.find_occurrence(STEPS, wanted)
        # Assert
        assert result is None


WINDOW = [mod.Step("$pytest", False, 2, 2), mod.Step("Edit", False, 3, 3)]


class TestShowSession:
    def test_returns_the_trigger_inputs_and_output(self):
        # Arrange
        lines = jsonl(
            user("fix the tests"),
            bash("pytest"),
            tool("Edit", {"file_path": "/home/dev/a.py"}),
            say("All pass"),
            user("next"),
            say("later"),
        )
        # Act
        result = mod.show_session("s", lines, WINDOW, HOME)
        # Assert
        assert result == {
            "session": "s",
            "trigger": "fix the tests",
            "steps": [
                {"step": "$pytest", "line": 2, "input": "pytest"},
                {"step": "Edit", "line": 3, "input": '{"file_path": "~/a.py"}'},
            ],
            "output": "All pass",
            "output_line": 4,
        }

    def test_takes_an_auto_continuation_as_the_trigger(self):
        # Arrange
        lines = jsonl(
            user("Implement the plan", origin={"kind": "auto-continuation"}),
            bash("pytest"),
            tool("Edit", {}),
        )
        # Act
        result = mod.show_session("s", lines, WINDOW, HOME)
        # Assert
        assert result["trigger"] == "Implement the plan"

    def test_redacts_the_trigger_and_output(self):
        # Arrange
        lines = jsonl(user("token=abc123xyz"), bash("pytest"), tool("Edit", {}), say("mail dev@example.com"))
        # Act
        result = mod.show_session("s", lines, WINDOW, HOME)
        # Assert
        assert (result["trigger"], result["output"]) == ("token=<redacted>", "mail <redacted>")

    def test_leaves_trigger_and_output_empty_when_there_are_none(self):
        # Arrange
        lines = jsonl(say("", isSidechain=True), bash("pytest"), tool("Edit", {}))
        # Act
        result = mod.show_session("s", lines, WINDOW, HOME)
        # Assert
        assert (result["trigger"], result["output"], result["output_line"]) == ("", "", None)

    def test_ignores_sidechain_text_and_what_follows_the_next_prompt(self):
        # Arrange
        lines = jsonl(
            user("go"),
            bash("pytest"),
            tool("Edit", {}),
            say("side", isSidechain=True),
            user("next"),
            say("later"),
        )
        # Act
        result = mod.show_session("s", lines, WINDOW, HOME)
        # Assert
        assert (result["trigger"], result["output"]) == ("go", "")


class TestFindProject:
    @pytest.mark.parametrize(
        ("env", "folder"),
        [
            ({}, FOLDER),
            ({"CLAUDE_CONFIG_DIR": "/c"}, os.path.join("/c", "projects", "-work-app")),
            (
                {"CLAUDE_CONFIG_DIR": "/c", "CLAUDE_CODE_PROJECT_DIR_NAME": "named"},
                os.path.join("/c", "projects", "named"),
            ),
        ],
    )
    def test_finds_the_folder_of_the_working_directory(self, env, folder):
        # Arrange
        deps, _out, _err, _reads = make_deps(existing={folder}, env=env)
        # Act
        result = mod.find_project(deps)[0]
        # Assert
        assert result == folder

    def test_climbs_to_the_git_root(self):
        # Arrange
        existing = {os.path.join(CWD, ".git"), FOLDER}
        deps, _out, _err, _reads = make_deps(existing=existing, cwd=CWD + "/src")
        # Act
        result = mod.find_project(deps)[0]
        # Assert
        assert result == FOLDER

    def test_never_climbs_above_the_git_root(self):
        # Arrange
        existing = {os.path.join(CWD, ".git"), os.path.join(PROJECTS, "-work")}
        deps, _out, _err, _reads = make_deps(existing=existing)
        # Act / Assert
        with pytest.raises(mod.HistoryError, match="no transcript folder"):
            mod.find_project(deps)

    def test_an_override_with_no_folder_does_not_fall_back(self):
        # Arrange
        env = {"CLAUDE_CONFIG_DIR": "/c", "CLAUDE_CODE_PROJECT_DIR_NAME": "named"}
        deps, _out, _err, _reads = make_deps(existing={os.path.join("/c", "projects", "-work-app")}, env=env)
        # Act / Assert
        with pytest.raises(mod.HistoryError, match="no transcript folder"):
            mod.find_project(deps)

    def test_matches_a_cut_long_name_by_its_recorded_cwd(self):
        # Arrange
        cwd = "/" + "a" * 220
        folder = os.path.join(PROJECTS, mod.folder_name(cwd)[:200] + "-hash1")
        deps, _out, _err, _reads = make_deps({transcript("s", folder): jsonl({"cwd": cwd})}, cwd=cwd)
        # Act
        result = mod.find_project(deps)[0]
        # Assert
        assert result == folder

    def test_rejects_a_cut_long_name_recorded_for_another_cwd(self):
        # Arrange
        cwd = "/" + "a" * 220
        folder = os.path.join(PROJECTS, mod.folder_name(cwd)[:200] + "-hash1")
        deps, _out, _err, _reads = make_deps({transcript("s", folder): jsonl({"cwd": cwd + "b"})}, cwd=cwd)
        # Act / Assert
        with pytest.raises(mod.HistoryError, match="no transcript folder"):
            mod.find_project(deps)


class TestTranscripts:
    def test_lists_the_transcripts_in_name_order(self):
        # Arrange
        deps, _out, _err, _reads = make_deps({transcript("b"): [], transcript("a"): []})
        # Act
        result = mod.transcripts(FOLDER, deps)
        # Assert
        assert result == [("a", transcript("a")), ("b", transcript("b"))]

    def test_keeps_a_link_that_stays_in_the_folder(self):
        # Arrange
        links = {transcript("a"): transcript("real")}
        deps, _out, _err, _reads = make_deps({transcript("a"): []}, links=links)
        # Act
        result = mod.transcripts(FOLDER, deps)
        # Assert
        assert result == [("a", transcript("real"))]

    def test_skips_other_files_and_nested_folders(self):
        # Arrange
        nested = os.path.join(FOLDER, "sub", "c.jsonl")
        deps, _out, _err, _reads = make_deps({os.path.join(FOLDER, "notes.txt"): [], nested: []})
        # Act
        result = mod.transcripts(FOLDER, deps)
        # Assert
        assert result == []

    def test_skips_a_link_that_leaves_the_folder(self):
        # Arrange
        links = {transcript("a"): "/elsewhere/a.jsonl"}
        deps, _out, _err, _reads = make_deps({transcript("a"): []}, links=links)
        # Act
        result = mod.transcripts(FOLDER, deps)
        # Assert
        assert result == []


class TestLoadSessions:
    def test_parses_each_file(self):
        # Arrange
        deps, _out, _err, _reads = make_deps(two_sessions())
        files = [("old", transcript("old")), ("new", transcript("new"))]
        # Act
        result = mod.load_sessions(files, deps)
        # Assert
        assert [item.sid for item in result] == ["old", "new"]

    def test_skips_a_file_that_is_gone(self):
        # Arrange
        deps, _out, _err, _reads = make_deps(two_sessions())
        files = [("gone", transcript("gone")), ("old", transcript("old"))]
        # Act
        result = mod.load_sessions(files, deps)
        # Assert
        assert [item.sid for item in result] == ["old"]

    def test_returns_nothing_for_no_files(self):
        # Arrange
        deps, _out, _err, _reads = make_deps()
        # Act
        result = mod.load_sessions([], deps)
        # Assert
        assert result == []

    @pytest.mark.parametrize("lines", [["not json\n"], ['{"type": "other"}\n']])
    def test_rejects_an_unrecognized_format(self, lines):
        # Arrange
        deps, _out, _err, _reads = make_deps({transcript("x"): lines})
        # Act / Assert
        with pytest.raises(mod.HistoryError, match="unrecognized transcript format"):
            mod.load_sessions([("x", transcript("x"))], deps)


def two_parsed():
    return [
        session("old", *two_step_records("2026-01-01T00:00:00Z")),
        session("new", *two_step_records("2026-02-01T00:00:00Z")),
    ]


class TestScan:
    def test_reports_candidates_newest_session_first(self):
        # Arrange
        sessions = two_parsed()
        # Act
        result = mod.scan(sessions, 2, None)
        # Assert
        assert result == {
            "sessions_scanned": 2,
            "skipped_lines": 0,
            "date_range": {"first": "2026-01-01T00:00:00Z", "last": "2026-02-01T00:00:00Z"},
            "candidates": [{"steps": ["$pytest", "Edit"], "sessions": 2, "session_ids": ["new", "old"]}],
        }

    def test_holds_no_message_text(self):
        # Arrange
        records = [user("private words"), bash("pytest private_arg"), say("private reply"), tool("Edit", {})]
        sessions = [session("s", *records)]
        # Act
        result = mod.scan(sessions, 1, None)
        # Assert
        assert result["candidates"]
        assert "private" not in json.dumps(result)

    @pytest.mark.parametrize(("min_sessions", "contains"), [(3, None), (2, "ruff")])
    def test_lists_no_candidate_when_filtered_out(self, min_sessions, contains):
        # Arrange
        sessions = two_parsed()
        # Act
        result = mod.scan(sessions, min_sessions, contains)
        # Assert
        assert result["candidates"] == []

    def test_keeps_a_candidate_that_holds_the_named_step(self):
        # Arrange
        sessions = two_parsed()
        # Act
        result = mod.scan(sessions, 2, "pytest")
        # Assert
        assert [item["steps"] for item in result["candidates"]] == [["$pytest", "Edit"]]

    def test_keeps_only_the_ten_newest_session_ids(self):
        # Arrange: the ids sort opposite to the timestamps
        sessions = [session(f"s{20 - day}", *two_step_records(f"2026-01-{day:02}T00:00:00Z")) for day in range(1, 12)]
        # Act
        result = mod.scan(sessions, 2, None)
        # Assert
        candidate = result["candidates"][0]
        assert (candidate["sessions"], candidate["session_ids"]) == (11, [f"s{n}" for n in range(9, 19)])

    def test_has_an_empty_date_range_without_sessions(self):
        # Arrange / Act
        result = mod.scan([], 1, None)
        # Assert
        assert result["date_range"] == {"first": None, "last": None}


FILES = [("old", transcript("old")), ("new", transcript("new"))]


class TestShow:
    @pytest.mark.parametrize(
        ("chosen", "limit", "shown"),
        [([], 3, ["new", "old"]), ([], 0, ["new"]), (["old"], 3, ["old"])],
    )
    def test_shows_the_chosen_sessions_newest_first(self, chosen, limit, shown):
        # Arrange
        deps, _out, _err, _reads = make_deps(two_sessions())
        # Act
        result = mod.show(FILES, ["$pytest", "Edit"], chosen, limit, deps)
        # Assert
        assert [item["session"] for item in result["sessions"]] == shown

    @pytest.mark.parametrize(
        ("wanted", "chosen", "message"),
        [
            (["$pytest"], ["nope"], "unknown session: nope"),
            (["$ruff"], [], r"unknown step: \$ruff"),
            ([], [], r"unknown step: \(none given\)"),
            (["Edit", "$pytest"], [], "unknown step sequence"),
        ],
    )
    def test_rejects_an_unknown_session_or_step(self, wanted, chosen, message):
        # Arrange
        deps, _out, _err, _reads = make_deps(two_sessions())
        # Act / Assert
        with pytest.raises(mod.HistoryError, match=message):
            mod.show(FILES, wanted, chosen, 3, deps)

    def test_shows_no_more_than_the_three_newest_sessions(self):
        # Arrange
        sids = ["d", "c", "b", "a"]
        files = {
            transcript(sid): jsonl(*two_step_records(f"2026-0{month}-01T00:00:00Z"))
            for month, sid in enumerate(sids, 1)
        }
        deps, _out, _err, _reads = make_deps(files)
        pairs = [(sid, transcript(sid)) for sid in sids]
        # Act
        result = mod.show(pairs, ["$pytest", "Edit"], [], 10, deps)
        # Assert
        assert [item["session"] for item in result["sessions"]] == ["a", "b", "c"]


class TestMain:
    @pytest.mark.parametrize(("contains", "steps"), [("pytest", [["$pytest", "Edit"]]), ("ruff", [])])
    def test_scan_filters_by_the_contains_step(self, contains, steps):
        # Arrange
        deps, out, _err, _reads = make_deps(two_sessions())
        # Act
        code = mod.main(["scan", "--min-sessions", "2", "--contains", contains], deps)
        # Assert
        assert (code, [item["steps"] for item in json.loads(out[0])["candidates"]]) == (0, steps)

    def test_scan_prints_json(self):
        # Arrange
        deps, out, _err, _reads = make_deps(two_sessions())
        # Act
        code = mod.main(["scan", "--min-sessions", "2"], deps)
        # Assert
        assert (code, json.loads(out[0])["sessions_scanned"]) == (0, 2)

    def test_show_prints_the_excerpts(self):
        # Arrange
        deps, out, _err, _reads = make_deps(two_sessions())
        # Act
        code = mod.main(["show", "--steps", "$pytest, Edit", "--max", "1"], deps)
        # Assert
        assert (code, [item["session"] for item in json.loads(out[0])["sessions"]]) == (0, ["new"])

    @pytest.mark.parametrize(
        ("files", "line"),
        [
            ({}, "workflow-history: no transcript folder for this directory"),
            ({transcript("x"): ["not json\n"]}, "workflow-history: unrecognized transcript format"),
        ],
    )
    def test_exits_1_with_one_line(self, files, line):
        # Arrange
        deps, out, err, _reads = make_deps(files)
        # Act
        code = mod.main(["scan"], deps)
        # Assert
        assert (code, out, err) == (1, [], [line])

    def test_does_not_use_sessions_as_a_path(self):
        # Arrange
        deps, _out, err, reads = make_deps(two_sessions())
        # Act
        code = mod.main(["show", "--steps", "Edit", "--sessions", "../../etc/passwd"], deps)
        # Assert
        assert (code, err, reads) == (1, ["workflow-history: unknown session: ../../etc/passwd"], [])

    @pytest.mark.parametrize("argv", [[], ["show"], ["scan", "--min-sessions", "x"]])
    def test_exits_2_for_bad_arguments(self, argv):
        # Arrange
        deps, _out, _err, _reads = make_deps()
        # Act
        with pytest.raises(SystemExit) as raised:
            mod.main(argv, deps)
        # Assert
        assert raised.value.code == 2


class TestEntry:
    @pytest.mark.parametrize("code", [0, 1])
    def test_returns_the_code_of_main(self, code, monkeypatch):
        # Arrange
        deps, _out, _err, _reads = make_deps()
        monkeypatch.setattr(mod, "real_deps", lambda: deps)
        monkeypatch.setattr(mod, "main", lambda argv, d: code if (argv, d) == (["scan"], deps) else 99)
        monkeypatch.setattr(sys, "argv", ["workflow_history.py", "scan"])
        # Act
        result = mod.entry()
        # Assert
        assert result == code

    @pytest.mark.parametrize(
        ("error", "line"),
        [
            (RuntimeError("first\nsecond"), "workflow-history: first"),
            (RuntimeError(), "workflow-history: RuntimeError"),
        ],
    )
    def test_turns_an_unexpected_error_into_one_line(self, error, line, monkeypatch):
        # Arrange
        deps, _out, err, _reads = make_deps()

        def fail(_argv, _deps):
            raise error

        monkeypatch.setattr(mod, "real_deps", lambda: deps)
        monkeypatch.setattr(mod, "main", fail)
        # Act
        result = mod.entry()
        # Assert
        assert (result, err) == (1, [line])


def test_excerpt_keeps_a_sibling_directory_that_only_shares_the_home_prefix():
    # Arrange
    text = "cd /home/devops/app && ls /home/dev/app"
    # Act
    result = mod.excerpt(text, "/home/dev")
    # Assert
    assert result == "cd /home/devops/app && ls ~/app"


BODY = "Base directory for this skill: /x\n\nThen invoke the `cdk:review` skill. Not for pushing."


def body(text=BODY, **extra):
    return user(text, isMeta=True, **extra)


@pytest.mark.parametrize(
    ("following", "expected"),
    [
        ([tool("Skill", {"skill": "cdk:push"})], ["cdk:commit", "cdk:push"]),
        ([tool("Skill", {"skill": "cdk:push"}, attributionSkill="cdk:commit")], ["cdk:commit", "cdk:push"]),
        ([tool("Skill", {"skill": "cdk:review"})], ["cdk:commit"]),
        ([bash("git status")], ["cdk:commit"]),
    ],
)
def test_a_running_skill_absorbs_only_what_it_names_and_plain_tools(following, expected):
    # Arrange
    lines = jsonl(
        tool("Skill", {"skill": "cdk:commit"}),
        body(),
        bash("ruff check", attributionSkill="cdk:commit"),
        user("done", origin={"kind": "peer"}),
        *following,
    )
    # Act
    result = mod.parse_session("s", lines)
    # Assert
    assert [step.name for step in result.steps] == expected


def test_a_running_skill_keeps_its_instructions_after_an_absorbed_skill_loads():
    # Arrange
    lines = jsonl(
        tool("Skill", {"skill": "cdk:commit"}),
        body("Base directory for this skill: /x\n\nRun `cdk:review`, then `cdk:push`."),
        bash("ruff check", attributionSkill="cdk:commit"),
        tool("Skill", {"skill": "cdk:review"}),
        body("Base directory for this skill: /y\n\nReview it."),
        tool("Skill", {"skill": "cdk:push"}),
    )
    # Act
    result = mod.parse_session("s", lines)
    # Assert
    assert [step.name for step in result.steps] == ["cdk:commit"]


def test_a_counted_skill_drops_the_earlier_instructions():
    # Arrange
    lines = jsonl(
        tool("Skill", {"skill": "cdk:commit"}),
        body(),
        bash("ruff check", attributionSkill="cdk:commit"),
        tool("Skill", {"skill": "cdk:push"}),
        body("Base directory for this skill: /y\n\nPush it."),
        tool("Skill", {"skill": "cdk:review"}),
    )
    # Act
    result = mod.parse_session("s", lines)
    # Assert
    assert [step.name for step in result.steps] == ["cdk:commit", "cdk:push", "cdk:review"]


def test_a_skill_with_no_recorded_instructions_absorbs_later_skills():
    # Arrange
    lines = jsonl(slash("deploy"), tool("Skill", {"skill": "cdk:push"}))
    # Act
    result = mod.parse_session("s", lines)
    # Assert
    assert [step.name for step in result.steps] == ["deploy"]


@pytest.mark.parametrize("content", [BODY, [{"type": "text", "text": BODY}]])
def test_skill_instructions_reads_a_loaded_skill(content):
    # Arrange
    record = {"type": "user", "isMeta": True, "message": {"content": content}}
    # Act
    result = mod.skill_instructions(record)
    # Assert
    assert result == BODY


@pytest.mark.parametrize("record", [user(BODY), body("some reminder"), body(isSidechain=True), say(BODY)])
def test_skill_instructions_ignores_other_entries(record):
    # Arrange / Act
    result = mod.skill_instructions(record)
    # Assert
    assert result == ""


@pytest.mark.parametrize(
    ("instructions", "name", "expected"),
    [
        ("run `cdk:push` now", "cdk:push", True),
        ("use /cdk:push.", "cdk:push", True),
        ("run cdk:push-tags", "cdk:push", False),
        ("run xcdk:push", "cdk:push", False),
    ],
)
def test_names_skill_matches_whole_names_only(instructions, name, expected):
    # Arrange / Act
    result = mod.names_skill(instructions, name)
    # Assert
    assert result is expected


@pytest.mark.parametrize(
    ("name", "is_skill", "busy", "instructions", "expected"),
    [
        ("Edit", False, False, "", True),
        ("cdk:push", True, True, BODY, True),
        ("cdk:review", True, True, BODY, False),
        ("Edit", False, True, BODY, False),
        ("cdk:push", True, True, "", False),
    ],
)
def test_is_counted(name, is_skill, busy, instructions, expected):
    # Arrange
    call = mod.Call(name, is_skill, None)
    # Act
    result = mod.is_counted(call, busy, instructions)
    # Assert
    assert result is expected


@pytest.mark.parametrize("content", ["Implement the plan", [{"type": "text", "text": " Implement the plan "}]])
def test_handoff_of_returns_an_auto_continuation_text(content):
    # Arrange
    record = {"type": "user", "origin": {"kind": "auto-continuation"}, "message": {"content": content}}
    # Act
    result = mod.handoff_of(record)
    # Assert
    assert result == "Implement the plan"


@pytest.mark.parametrize(
    "record",
    [
        user("typed"),
        user("x", origin={"kind": "peer"}),
        user("x", origin={"kind": "auto-continuation"}, isSidechain=True),
        user("  ", origin={"kind": "auto-continuation"}),
    ],
)
def test_handoff_of_ignores_other_entries(record):
    # Arrange / Act
    result = mod.handoff_of(record)
    # Assert
    assert result is None


def used(call_id, name="Edit", payload=None):
    block = {"type": "tool_use", "id": call_id, "name": name, "input": payload or {}}
    return {"type": "assistant", "message": {"content": [block]}}


def stamped(records, stamp):
    return [{**record, "timestamp": stamp} for record in records]


HISTORY = [used("t1", "Bash", {"command": "pytest"}), used("t2")]
ORIGINAL = stamped(HISTORY, "2026-01-01T00:00:00Z")
# Resumed copies keep the ids and add later work; "a" sorts before "z" to show file order does not matter.
RESUMED = ORIGINAL + stamped([used("t3", "Write")], "2026-02-01T00:00:00Z")


@pytest.mark.parametrize(("keys", "ident"), [(["a", "b"], ("a", "b")), ([], ())])
def test_occurrence_key_joins_the_call_keys(keys, ident):
    # Arrange / Act
    result = mod.occurrence_key(keys)
    # Assert
    assert result == ident


@pytest.mark.parametrize("keys", [[None], ["a", None]])
def test_occurrence_key_is_none_when_a_call_has_no_key(keys):
    # Arrange / Act
    result = mod.occurrence_key(keys)
    # Assert
    assert result is None


def test_parse_session_keeps_the_tool_use_id_and_the_command_uuid():
    # Arrange
    records = [slash("cdk:commit-changes", uuid="u1"), say("done"), user("next"), used("t9", "Write")]
    # Act
    result = mod.parse_session("s", jsonl(*records))
    # Assert
    assert [step.key for step in result.steps] == ["u1", "t9"]


@pytest.mark.parametrize("sids", [("a-copy", "z-original"), ("z-copy", "a-original")])
def test_scan_counts_a_copied_call_once_for_the_original(sids):
    # Arrange
    copy, original = sids
    sessions = [mod.parse_session(copy, jsonl(*RESUMED)), mod.parse_session(original, jsonl(*ORIGINAL))]
    # Act
    result = mod.scan(sessions, 1, None)
    # Assert
    found = {tuple(item["steps"]): item["session_ids"] for item in result["candidates"]}
    assert found == {("$pytest", "Edit"): [original], ("$pytest", "Edit", "Write"): [copy]}


def test_find_sequences_counts_separate_calls_and_calls_without_a_key():
    # Arrange
    names = {"a": ["x", "y"], "b": ["x", "y"], "c": ["x", "y"]}
    keys = {"a": ["1", "2"], "b": ["3", "4"], "c": [None, None]}
    # Act
    result = mod.find_sequences(names, 1, keys)
    # Assert
    assert result == {("x", "y"): {"a", "b", "c"}}


def test_find_occurrence_skips_a_claimed_run_and_takes_a_later_one():
    # Arrange
    records = [*RESUMED, used("t4", "Bash", {"command": "pytest"}), used("t5")]
    steps = mod.parse_session("copy", jsonl(*records)).steps
    # Act
    result = mod.find_occurrence(steps, ["$pytest", "Edit"], {("t1", "t2")})
    # Assert
    assert [step.key for step in result] == ["t4", "t5"]


def test_show_skips_a_session_that_only_copied_the_steps():
    # Arrange
    files = {transcript("a-copy"): jsonl(*RESUMED), transcript("z-original"): jsonl(*ORIGINAL)}
    deps, _out, _err, _reads = make_deps(files)
    pairs = [("a-copy", transcript("a-copy")), ("z-original", transcript("z-original"))]
    # Act
    result = mod.show(pairs, ["$pytest", "Edit"], [], 3, deps)
    # Assert
    assert [item["session"] for item in result["sessions"]] == ["z-original"]


@pytest.mark.parametrize(("chosen", "shown"), [("a-copy", "a-copy"), ("z-original", "z-original")])
def test_show_finds_the_steps_in_a_session_chosen_alone(chosen, shown):
    # Arrange
    files = {transcript("a-copy"): jsonl(*RESUMED), transcript("z-original"): jsonl(*ORIGINAL)}
    deps, _out, _err, _reads = make_deps(files)
    pairs = [("a-copy", transcript("a-copy")), ("z-original", transcript("z-original"))]
    # Act
    result = mod.show(pairs, ["$pytest", "Edit"], [chosen], 3, deps)
    # Assert
    assert [item["session"] for item in result["sessions"]] == [shown]


def test_show_does_not_offer_a_copy_of_the_originals_second_run():
    # Arrange
    run = [used("t1", "Bash", {"command": "pytest"}), used("t2")]
    again = [used("t3", "Bash", {"command": "pytest"}), used("t4")]
    original = stamped([*run, *again], "2026-01-01T00:00:00Z")
    copy = original + stamped([used("t5", "Write")], "2026-02-01T00:00:00Z")
    files = {transcript("orig"): jsonl(*original), transcript("copy"): jsonl(*copy)}
    deps, _out, _err, _reads = make_deps(files)
    pairs = [("copy", transcript("copy")), ("orig", transcript("orig"))]
    # Act
    result = mod.show(pairs, ["$pytest", "Edit"], [], 3, deps)
    # Assert
    assert [item["session"] for item in result["sessions"]] == ["orig"]


@pytest.mark.parametrize(
    ("sequence", "step"),
    [
        (("cdk:commit-changes",), "commit-changes"),
        (("deploy",), "/deploy"),
        (("cdk:commit-changes",), "/commit-changes"),
    ],
)
def test_has_step_matches_a_namespaced_or_slashed_name(sequence, step):
    # Arrange / Act
    result = mod.has_step(sequence, step)
    # Assert
    assert result is True


@pytest.mark.parametrize("step", ["changes", "cdk"])
def test_has_step_does_not_match_part_of_a_namespaced_name(step):
    # Arrange / Act
    result = mod.has_step(("cdk:commit-changes",), step)
    # Assert
    assert result is False


@pytest.mark.parametrize(
    ("command", "program"),
    [
        ('for f in a b; do ruff check "$f"; done', "$ruff"),
        ("if make build; then echo ok; fi", "$make:build"),
        ("while ! curl -s localhost; do sleep 1; done", "$curl"),
        ("[[ -f x ]] && pytest", "$pytest"),
        (". .venv/bin/activate && pytest -q", "$pytest"),
        ("cd src  # enter\npytest", "$pytest"),
    ],
)
def test_program_of_skips_keywords_dot_and_comments(command, program):
    # Arrange / Act
    result = first_program(command)
    # Assert
    assert result == program


@pytest.mark.parametrize("command", ["case $x in a) ls;; esac", "for f in a b"])
def test_program_of_finds_no_program_in_keywords_alone(command):
    # Arrange / Act
    result = first_program(command)
    # Assert
    assert result is None


@pytest.mark.parametrize(
    "text",
    [
        "export DB_PASS=hunter2value",
        "MYSQL_PWD=hunter2value mysql",
        "curl -H 'Authorization: Basic aHVudGVyMnZhbHVl' https://a.test",
        "curl -u admin:hunter2value https://a.test",
        "curl --user=admin:hunter2value https://a.test",
    ],
)
def test_redact_hides_password_variables_basic_auth_and_user_flags(text):
    # Arrange / Act
    result = mod.redact(text)
    # Assert
    assert [secret for secret in ("hunter2value", "aHVudGVyMnZhbHVl") if secret in result] == []
    assert "<redacted>" in result


@pytest.mark.parametrize("text", ["PWD=/work/app", "OLDPWD=/work", "docker run -u 1000:1000 img"])
def test_redact_keeps_the_working_directory_and_numeric_users(text):
    # Arrange / Act
    result = mod.redact(text)
    # Assert
    assert result == text


def test_scan_leaves_out_the_excluded_session():
    # Arrange
    files = {transcript(sid): jsonl(*two_step_records("2026-01-01T00:00:00Z")) for sid in ("past", "live")}
    deps, out, _err, _reads = make_deps(files)
    # Act
    code = mod.main(["scan", "--min-sessions", "1", "--exclude-session", "live"], deps)
    # Assert
    assert (code, json.loads(out[0])["candidates"][0]["session_ids"]) == (0, ["past"])


class TestSubcommandSteps:
    @pytest.mark.parametrize(
        ("command", "step"),
        [
            ("git commit -m x", "$git:commit"),
            ("npm test", "$npm:test"),
            ("npm run build && rsync -a out/ host:/srv", "$npm:run:build"),
            ("gh pr create --title x", "$gh:pr:create"),
            ("docker compose up -d", "$docker:compose:up"),
            ("git -C /home/dev/private-project push", "$git:push"),
            ("cargo build --release", "$cargo:build"),
        ],
    )
    def test_names_the_subcommand_of_a_known_runner(self, command, step):
        # Arrange / Act
        result = first_program(command)
        # Assert
        assert result == step

    @pytest.mark.parametrize(
        ("command", "step"),
        [
            ("npm --version", "$npm"),
            ("make build/app.o", "$make"),
            ("make API_TOKEN=abc123", "$make"),
            ("git $SUB", "$git"),
            ("git && echo done", "$git"),
            ("npm run ./scripts/x", "$npm:run"),
            ("make sk-" + "abcdef123456", "$make"),
            ("make " + "a" * 40, "$make"),
            ("python3 build.py", "$python3"),
        ],
    )
    def test_takes_no_other_argument(self, command, step):
        # Arrange / Act
        result = first_program(command)
        # Assert
        assert result == step

    @pytest.mark.parametrize("command", ["git status", "git diff --stat", "git log --oneline", "git -C x show HEAD"])
    def test_a_look_only_git_call_is_not_a_step(self, command):
        # Arrange / Act
        calls = mod.entry_calls(bash(command))
        # Assert
        assert calls == []

    @pytest.mark.parametrize("asked", ["git", "$git", "commit", "git:commit", "$git:commit"])
    def test_a_named_step_finds_the_subcommand(self, asked):
        # Arrange / Act
        found = mod.has_step(("$git:commit", "Edit"), asked)
        # Assert
        assert found

    @pytest.mark.parametrize("asked", ["gi", "git:push", "cdk"])
    def test_a_named_step_does_not_match_another_one(self, asked):
        # Arrange / Act
        found = mod.has_step(("$git:commit", "cdk:build-skill"), asked)
        # Assert
        assert not found


HEREDOC_COMMIT = 'git commit -m "$(cat <<\'EOF\'\nsay \\"hi\\"; hunter2\nEOF\n)"'


class TestSplitCommands:
    @pytest.mark.parametrize(
        ("command", "parts"),
        [
            ("make build && make smoke", ["make build", "make smoke"]),
            ("make build; make smoke", ["make build", "make smoke"]),
            ("make build\nmake smoke\n", ["make build", "make smoke"]),
            ("make build &&\nmake smoke", ["make build", "make smoke"]),
            ("make build || make clean", ["make build || make clean"]),
            ("make build |\ntee out", ["make build |\ntee out"]),
            ("echo 'a; b && c' && make build", ["echo 'a; b && c'", "make build"]),
            ("echo $(date; id) && make build", ["echo $(date; id)", "make build"]),
            ("echo `date; id`; make build", ["echo `date; id`", "make build"]),
            ("make build # then; hunter2", ["make build"]),
            ("cat <<EOF\nhunter2; x\nEOF\nmake build", ["cat <<EOF", "make build"]),
            ("cat <<-'END' >f\n\thunter2\n\tEND\nmake build", ["cat <<-'END' >f", "make build"]),
            ("cat <<< hunter2; make build", ["cat <<< hunter2", "make build"]),
            ("cat <<EOF\nmake smoke", ["cat <<EOF"]),
            (HEREDOC_COMMIT, ["git commit -m \"$(cat <<'EOF'\n)\""]),
        ],
    )
    def test_splits_top_level_parts_without_heredoc_bodies_or_comments(self, command, parts):
        # Arrange / Act
        result = mod.split_commands(command)
        # Assert
        assert result == parts

    @pytest.mark.parametrize("command", ['echo "open', "echo 'open", "echo $(date", "echo `date"])
    def test_returns_none_for_unbalanced_quoting(self, command):
        # Arrange / Act
        result = mod.split_commands(command)
        # Assert
        assert result is None

    @pytest.mark.parametrize("command", ["", "  \n ; && ", "# only a comment"])
    def test_returns_no_parts_for_nothing_to_run(self, command):
        # Arrange / Act
        result = mod.split_commands(command)
        # Assert
        assert result == []


class TestProgramsOf:
    @pytest.mark.parametrize(
        ("command", "programs"),
        [
            ("make build && make smoke", ["$make:build", "$make:smoke"]),
            ("cd app && make build", ["$make:build"]),
            ("(cd app && make build) && make smoke", ["$make:build", "$make:smoke"]),
            ("if test -f x; then make build; fi", ["$test", "$make:build"]),
            ("VERSION=$(cat v); docker build .", ["$docker:build"]),
            ("git commit -m 'x && y' && git push", ["$git:commit", "$git:push"]),
            (HEREDOC_COMMIT + " && git push", ["$git:commit", "$git:push"]),
            ("make build | tee out", ["$make:build"]),
        ],
    )
    def test_names_the_program_of_each_part(self, command, programs):
        # Arrange / Act
        result = mod.programs_of(command)
        # Assert
        assert result == programs

    @pytest.mark.parametrize(
        "command",
        [
            "",
            "cd src",
            '"unbalanced',
            "case $x in a) make build;; b) deploy;; esac",
            "make build && case x in a) deploy;; esac",
            "for f in a; do case $f in a) deploy;; esac; done",
        ],
    )
    def test_names_nothing_it_cannot_read_safely(self, command):
        # Arrange / Act
        result = mod.programs_of(command)
        # Assert
        assert result == []


class TestChainedSteps:
    def test_gives_one_step_per_part_with_distinct_keys(self):
        # Arrange
        record = used("t1", "Bash", {"command": "make build && cat x && make smoke"})
        # Act
        result = mod.entry_calls(record)
        # Assert
        assert [(call.name, call.key) for call in result] == [("$make:build", "t1"), ("$make:smoke", "t1#1")]

    def test_scan_finds_a_workflow_that_ran_as_one_call(self):
        # Arrange
        command = "make build && make smoke"
        sessions = [session(sid, used(sid, "Bash", {"command": command})) for sid in ("a", "b", "c")]
        # Act
        result = mod.scan(sessions, 3, None)
        # Assert
        assert [(c["steps"], c["sessions"]) for c in result["candidates"]] == [(["$make:build", "$make:smoke"], 3)]

    def test_show_finds_every_step_of_one_call(self):
        # Arrange
        command = "make build && make smoke && make build"
        call = used("t1", "Bash", {"command": command})
        deps, out, _err, _reads = make_deps({transcript("s"): jsonl(user("go"), call, say("ok"))})
        # Act
        code = mod.main(["show", "--steps", "$make:build,$make:smoke,$make:build"], deps)
        # Assert
        steps = json.loads(out[0])["sessions"][0]["steps"]
        assert (code, [(s["line"], s["input"]) for s in steps]) == (0, [(2, command)] * 3)


class TestOutsideOf:
    @pytest.mark.parametrize("cwd", ["/work-app", "/work/app-old", "/work", "/elsewhere"])
    def test_is_true_for_a_record_from_another_directory(self, cwd):
        # Arrange
        outside = mod.outside_of(CWD, lambda path: path)
        # Act
        result = outside({"cwd": cwd})
        # Assert
        assert result is True

    @pytest.mark.parametrize("record", [{"cwd": CWD}, {"cwd": CWD + "/sub"}, {}, {"cwd": 7}])
    def test_is_false_inside_the_directory_or_without_a_cwd(self, record):
        # Arrange
        outside = mod.outside_of(CWD, lambda path: path)
        # Act
        result = outside(record)
        # Assert
        assert result is False

    def test_compares_resolved_paths(self):
        # Arrange
        links = {"/link/app": CWD, CWD: CWD}
        outside = mod.outside_of(CWD, links.__getitem__)
        # Act
        result = outside({"cwd": "/link/app"})
        # Assert
        assert result is False


def recorded(cwd, prompt="go", answer="done"):
    """One two-step session whose records all carry `cwd`."""
    return jsonl(
        user(prompt, cwd=cwd),
        bash("pytest", cwd=cwd),
        tool("Edit", {"file_path": "a.py"}, cwd=cwd),
        say(answer, cwd=cwd),
    )


class TestRecordedDirectory:
    def test_scan_skips_a_directory_that_shares_the_folder_name(self):
        # Arrange
        files = {transcript("mine"): recorded(CWD), transcript("theirs"): recorded("/work-app")}
        deps, out, _err, _reads = make_deps(files)
        # Act
        code = mod.main(["scan", "--min-sessions", "1"], deps)
        # Assert
        result = json.loads(out[0])
        assert (code, result["sessions_scanned"], result["candidates"][0]["session_ids"]) == (0, 1, ["mine"])

    def test_show_takes_no_text_from_another_directory(self):
        # Arrange
        lines = jsonl(user("mine", cwd=CWD), bash("pytest", cwd=CWD), tool("Edit", {}, cwd=CWD))
        lines += jsonl(say("theirs", cwd="/work-app"))
        deps, out, _err, _reads = make_deps({transcript("s"): lines})
        # Act
        code = mod.main(["show", "--steps", "$pytest,Edit"], deps)
        # Assert
        shown = json.loads(out[0])["sessions"][0]
        assert (code, shown["trigger"], shown["output"]) == (0, "mine", "")

    def test_keeps_the_git_root_records_when_run_from_a_subfolder(self):
        # Arrange
        existing = {os.path.join(CWD, ".git")}
        deps, out, _err, _reads = make_deps({transcript("s"): recorded(CWD)}, existing=existing, cwd=CWD + "/src")
        # Act
        code = mod.main(["scan", "--min-sessions", "1"], deps)
        # Assert
        assert (code, json.loads(out[0])["sessions_scanned"]) == (0, 1)

    def test_only_foreign_sessions_give_an_empty_scan(self):
        # Arrange
        deps, out, err, _reads = make_deps({transcript("s"): recorded("/work-app")})
        # Act
        code = mod.main(["scan"], deps)
        # Assert
        assert (code, err, json.loads(out[0])["sessions_scanned"]) == (0, [], 0)


@pytest.mark.parametrize(
    ("command", "programs"),
    [
        ('set -- a "" hunter2', []),
        ('export A="" hunter2 && make build', ["$make:build"]),
        ("files=(a/SKILL.md hunter2); make build", ["$make:build"]),
        ("files=(\n  hunter2\n  secret\n)\nmake build", ["$make:build"]),
        ("LANG= make build", ["$make:build"]),
        ('commit_all(){ git commit -m "$1"; }; commit_all one; commit_all two', ["$git:commit"]),
        ("function post { curl -s x; }\npost a && make build", ["$curl", "$make:build"]),
        ("for f in a; do break; continue; shift; return 1; local x=$?; done; make build", ["$make:build"]),
        ("for f in a; do make build; done 2>&1 | tail -3", ["$make:build"]),
    ],
)
def test_programs_of_takes_no_argument_element_or_function_name(command, programs):
    # Arrange / Act
    result = mod.programs_of(command)
    # Assert
    assert result == programs


@pytest.mark.parametrize(
    "command",
    [
        "cat <<'END-NOTE'\nhunter2 x\nEND-NOTE\nmake build",
        'cat <<"END MARK"\nhunter2 x\nEND MARK\nmake build',
        "cat <<1\nhunter2\n1\nmake build",
        "cat <<END.1\nhunter2\nEND.1\nmake build",
    ],
)
def test_programs_of_skips_a_heredoc_body_with_any_delimiter(command):
    # Arrange / Act
    result = mod.programs_of(command)
    # Assert
    assert result == ["$cat", "$make:build"]


@pytest.mark.parametrize(
    "text",
    [
        'docker login -u me -p "hunter2value" reg.io',
        "docker login -u me -p 'hunter2value' reg.io",
        "docker login -phunter2value",
        'mysql -u root -p"hunter2value" db',
        'mysqldump -h x -p"hunter2value" db',
        'docker login -u me -p \\"hunter2value\\" reg.io',
        'curl -u bob:"hunter2value" x',
        'curl -u "bob:my hunter2value" x',
        "curl --user='bob:hunter2value pw' x",
    ],
)
def test_redact_hides_a_quoted_or_attached_password(text):
    # Arrange / Act
    result = mod.redact(text)
    # Assert
    assert "hunter2value" not in result
    assert "<redacted>" in result


def test_redact_keeps_a_quoted_numeric_user_and_group():
    # Arrange
    text = 'docker run -u "1000:1000" img'
    # Act
    result = mod.redact(text)
    # Assert
    assert result == text


@pytest.mark.parametrize(
    ("command", "step"),
    [
        ("git --no-pager log -3", "$git:log"),
        ("git --no-pager commit -m x", "$git:commit"),
        ("git --git-dir=/home/dev/x/.git push", "$git:push"),
        ("git --work-tree /home/dev/private push", "$git:push"),
        ("npm --prefix web run build", "$npm:run:build"),
        ("pnpm -C web test", "$pnpm:test"),
        ("make -C dir build", "$make:build"),
        ("gh -R o/r pr create", "$gh:pr:create"),
        ("docker --context prod compose up", "$docker:compose:up"),
    ],
)
def test_program_of_reads_the_subcommand_past_global_options(command, step):
    # Arrange / Act
    result = first_program(command)
    # Assert
    assert result == step


@pytest.mark.parametrize(
    ("command", "programs"),
    [
        ("((i++))\nnpm test", ["$npm:test"]),
        ("(( count > 0 )) && npm test", ["$npm:test"]),
        ("[[ $a == x && foo == y ]] && npm test", ["$npm:test"]),
        ("if (( n )); then make build; fi", ["$make:build"]),
    ],
)
def test_programs_of_takes_no_operand_of_a_test_or_arithmetic_block(command, programs):
    # Arrange / Act
    result = mod.programs_of(command)
    # Assert
    assert result == programs


@pytest.mark.parametrize(("same", "is_outside"), [(True, False), (False, True)])
def test_outside_of_asks_the_disk_when_only_the_case_differs(same, is_outside):
    # Arrange
    outside = mod.outside_of("/work/app", lambda path: path, lambda first, second: same)
    # Act
    result = outside({"cwd": "/Work/App/sub"})
    # Assert
    assert result is is_outside


def test_outside_of_treats_a_path_the_disk_cannot_stat_as_outside():
    # Arrange
    def missing(first, second):
        raise FileNotFoundError(first)

    outside = mod.outside_of("/work/app", lambda path: path, missing)
    # Act
    result = outside({"cwd": "/WORK/app"})
    # Assert
    assert result is True


@pytest.mark.parametrize(
    ("command", "programs"),
    [
        ("[[ $v =~ ^[[:digit:]]+hunter2 ]] && npm test", ["$npm:test"]),
        ("(( (x*(y+1)) > 3 && hunter2 )) && make build", ["$make:build"]),
        ("[[ $a =~ [[:space:]] && hunter2 == $b ]] && npm test", ["$npm:test"]),
        ('echo "$((1<<20))"\nnpm test\nmake build', ["$echo", "$npm:test", "$make:build"]),
        ("x=$(( (1<<20) ))\nnpm test\nmake build", ["$npm:test", "$make:build"]),
        ("for ((i=0;i<3;i++)); do make build; done", ["$make:build"]),
    ],
)
def test_programs_of_keeps_nested_blocks_and_shifts_out_of_the_steps(command, programs):
    # Arrange / Act
    result = mod.programs_of(command)
    # Assert
    assert result == programs


@pytest.mark.parametrize(
    "text",
    [
        "curl -u 'CORP\\bob:pa&hunter2value' x",
        "curl -u bob:pa\\&hunter2value x",
        'curl -u "bob:pa&hunter2value',
        "curl --user=bob:pa;hunter2value x",
    ],
)
def test_redact_hides_the_whole_password_after_a_shell_character(text):
    # Arrange / Act
    result = mod.redact(text)
    # Assert
    assert "hunter2value" not in result
    assert "<redacted>" in result


@pytest.mark.parametrize(
    ("command", "step"),
    [
        ("npm -s run build", "$npm:run:build"),
        ("pnpm -r build", "$pnpm:build"),
        ("make -j4 build", "$make:build"),
        ("docker compose -f x.yml up", "$docker:compose:up"),
        ("docker compose -p myproject up", "$docker:compose:up"),
        ("npm run -w web build", "$npm:run:build"),
    ],
)
def test_program_of_skips_options_before_either_subcommand_word(command, step):
    # Arrange / Act
    result = first_program(command)
    # Assert
    assert result == step


@pytest.mark.parametrize(
    ("command", "programs"),
    [
        ("[[ -n $(cat <<EOF\na) first ]] x\nhunter2 text\nEOF\n) ]]\nnpm test", ["$npm:test"]),
        ("[[ $(grep -c x <<EOF\ndon't\nEOF\n) -gt 0 ]] && npm test", ["$npm:test"]),
        ("(( $(wc -l <<EOF\nhunter2\nEOF\n) > 0 )) && make build", ["$make:build"]),
        ('echo "$((git log | head -1); echo x)" && npm test', ["$echo", "$npm:test"]),
        ('echo "$(( (1<<20) ))"\nnpm test', ["$echo", "$npm:test"]),
    ],
)
def test_programs_of_reads_a_heredoc_inside_a_substitution_inside_a_test(command, programs):
    # Arrange / Act
    result = mod.programs_of(command)
    # Assert
    assert result == programs


@pytest.mark.parametrize(
    ("command", "step"),
    [("npm run -w | hunter2 foo", "$npm:run"), ("git -C | hunter2", "$git"), ("make -f && hunter2", "$make")],
)
def test_program_of_never_takes_an_option_value_from_past_a_separator(command, step):
    # Arrange / Act
    result = first_program(command)
    # Assert
    assert result == step


@pytest.mark.parametrize(
    ("program", "words", "expected"),
    [
        ("git", ["commit"], ":commit"),
        ("gh", ["pr", "create"], ":pr:create"),
        ("python3", ["build"], ""),
        ("git", ["$SUB"], ""),
    ],
)
def test_subcommand_of_names_only_a_safe_word_of_a_known_runner(program, words, expected):
    # Arrange
    remaining = iter(words)
    # Act
    result = mod.subcommand_of(program, remaining)
    # Assert
    assert result == expected


@pytest.mark.parametrize(
    ("activity", "ordered"),
    [
        ([("a", "2026-02-01T00:00:00Z"), ("b", "2026-01-01T00:00:00Z")], ["b", "a"]),
        ([("b", "2026-01-01T00:00:00Z"), ("a", "2026-01-01T00:00:00Z")], ["a", "b"]),
        ([("a", "2026-01-01T00:00:00Z"), ("b", None)], ["b", "a"]),
        ([], []),
    ],
)
def test_oldest_first_orders_by_last_activity_then_session_id(activity, ordered):
    # Arrange
    sessions = [mod.Session(sid, [], 0, True, None, last) for sid, last in activity]
    # Act
    result = mod.oldest_first(sessions)
    # Assert
    assert [item.sid for item in result] == ordered


def test_split_commands_stays_linear_on_many_unclosed_openers():
    # Arrange
    command = "[[ " * 40_000
    start = time.perf_counter()
    # Act
    mod.split_commands(command)
    # Assert
    assert time.perf_counter() - start < 2


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("DB_PASSWORD=ab&cdef", "DB_PASSWORD=<redacted>"),
        ("export API_TOKEN=ab;cdef", "export API_TOKEN=<redacted>"),
        ("  secret: ab,cdef", "  secret: <redacted>"),
        ("x\nPASS=ab}cdef\ny", "x\nPASS=<redacted>\ny"),
        ("DB_PASSWORD=&cdef", "DB_PASSWORD=<redacted>"),
        ("DB_PASSWORD=;cdef rest", "DB_PASSWORD=<redacted> rest"),
        ('password=ab&token="x hunter2value"', "password=<redacted>"),
    ],
)
def test_redact_takes_the_whole_unquoted_value_of_a_key_that_starts_a_line(text, expected):
    # Arrange / Act
    result = mod.redact(text)
    # Assert
    assert result == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("GET /x?token=abc123&page=2", "GET /x?token=<redacted>&page=2"),
        ("run with token=abc123;next", "run with token=<redacted>;next"),
        ("{secret: abc123}", "{secret: <redacted>}"),
        ("PWD=/work/a;b", "PWD=/work/a;b"),
        ("name=ab&cdef", "name=ab&cdef"),
    ],
)
def test_redact_keeps_delimiters_elsewhere(text, expected):
    # Arrange / Act
    result = mod.redact(text)
    # Assert
    assert result == expected


@pytest.mark.parametrize(
    "opener",
    [
        "sshpass -v ",
        "redis-cli x ",
        "pass= ",
        "Pwd: str ",
        ",-u",
        ",-uabc",
        "\npassword ",
        "\nexport ",
        "\npwd: str ",
        " \t",
        "token_",
    ],
)
def test_redact_stays_linear_on_many_unfinished_secret_openers(opener):
    # Arrange
    text = opener * (120_000 // len(opener))
    start = time.perf_counter()
    # Act
    mod.redact(text)
    # Assert
    assert time.perf_counter() - start < 2
