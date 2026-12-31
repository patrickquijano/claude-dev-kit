import json

import pytest
from support import load_script

mod = load_script("skills/cherry-pick-commits/scripts/list_commits.py")

TARGET = "refs/remotes/origin/main"
SOURCE = "refs/heads/feat/x"


def record(n, subject="subj"):
    return "\x00".join([f"{n:040x}", f"{n:07x}", "2026-01-02", "Ann", subject]) + "\x00"


def log_text(*records):
    return "\n".join(records) + "\n"


def commits(n):
    return mod.parse_commits(log_text(*[record(i + 1) for i in range(n)]))


def sizes(pages):
    return [len(question["options"]) for call in pages for question in call]


class Stub:
    def __init__(self, *results):
        self.results = list(results)
        self.calls, self.out, self.err = [], [], []

    def run(self, args):
        self.calls.append(list(args))
        return self.results.pop(0)

    def deps(self):
        return mod.Deps(run=self.run, log=self.out.append, error=self.err.append)


class TestValidRef:
    @pytest.mark.parametrize("value", [TARGET, SOURCE, "refs/heads/release/1.2"])
    def test_accepts_a_full_branch_ref(self, value):
        # Arrange / Act
        result = mod.valid_ref(value)
        # Assert
        assert result is True

    @pytest.mark.parametrize("value", ["", "main", "refs/tags/v1", "refs/heads/a..b", "refs/heads/a;b", "--all"])
    def test_rejects_short_unsafe_and_range_names(self, value):
        # Arrange / Act
        result = mod.valid_ref(value)
        # Assert
        assert result is False


class TestParseCommits:
    def test_keeps_the_order_git_printed(self):
        # Arrange
        text = log_text(record(2, "second"), record(1, "first"))
        # Act
        found = mod.parse_commits(text)
        # Assert
        assert [c["subject"] for c in found] == ["second", "first"]
        assert found[1]["sha"] == f"{1:040x}"

    def test_drops_signature_text_printed_before_a_record(self):
        # Arrange
        text = 'Good "git" signature for a@example.com\n' + record(1)
        # Act
        found = mod.parse_commits(text)
        # Assert
        assert [c["sha"] for c in found] == [f"{1:040x}"]

    @pytest.mark.parametrize("text", ["", "\n", "abc\x00def"])
    def test_returns_nothing_for_empty_or_partial_text(self, text):
        # Arrange / Act
        found = mod.parse_commits(text)
        # Assert
        assert found == []


class TestPageSizes:
    @pytest.mark.parametrize(("count", "expected"), [(1, [1]), (4, [4]), (5, [3, 2]), (9, [4, 3, 2]), (8, [4, 4])])
    def test_never_leaves_a_lone_option_after_a_full_question(self, count, expected):
        # Arrange / Act
        result = mod.page_sizes(count)
        # Assert
        assert result == expected

    @pytest.mark.parametrize("count", [0, -1])
    def test_returns_nothing_without_options(self, count):
        # Arrange / Act
        result = mod.page_sizes(count)
        # Assert
        assert result == []


class TestCommitOption:
    def test_starts_the_label_with_the_short_sha(self):
        # Arrange
        commit = commits(1)[0]
        # Act
        option = mod.commit_option(commit)
        # Assert
        assert option == {"label": "0000001 subj", "description": "2026-01-02 Ann: subj"}

    def test_cuts_a_long_subject(self):
        # Arrange
        commit = commits(1)[0] | {"subject": "s" * 300}
        # Act
        option = mod.commit_option(commit)
        # Assert
        assert len(option["description"]) == 120
        assert len(option["label"]) == 58

    def test_has_no_trailing_space_without_a_subject(self):
        # Arrange
        commit = commits(1)[0] | {"subject": ""}
        # Act
        option = mod.commit_option(commit)
        # Assert
        assert option["label"] == "0000001"


class TestPageCommits:
    def test_groups_at_most_four_questions_per_call(self):
        # Arrange
        many = commits(18)
        # Act
        pages = mod.page_commits(many)
        # Assert
        assert [len(call) for call in pages] == [4, 1]
        assert sizes(pages) == [4, 4, 4, 4, 2]
        assert all(q["multiSelect"] and len(q["header"]) <= 12 for call in pages for q in call)

    def test_gives_a_single_commit_a_second_option(self):
        # Arrange
        one = commits(1)
        # Act
        pages = mod.page_commits(one)
        # Assert
        assert [o["label"] for o in pages[0][0]["options"]] == ["0000001 subj", "Pick nothing"]

    def test_keeps_a_header_within_the_limit_on_many_pages(self):
        # Arrange
        many = commits(600)
        # Act
        pages = mod.page_commits(many)
        # Assert
        assert max(len(q["header"]) for call in pages for q in call) <= 12

    def test_adds_no_pick_nothing_option_to_two_commits(self):
        # Arrange
        two = commits(2)
        # Act
        pages = mod.page_commits(two)
        # Assert
        assert [o["label"] for o in pages[0][0]["options"]] == ["0000001 subj", "0000002 subj"]

    def test_returns_nothing_without_commits(self):
        # Arrange / Act
        pages = mod.page_commits([])
        # Assert
        assert pages == []


class TestErrorLine:
    @pytest.mark.parametrize(
        ("stderr", "expected"),
        [
            ("\n fatal: bad revision\nmore", "fatal: bad revision"),
            ("fatal: no newline", "fatal: no newline"),
            ("", "git exited 128"),
            ("\n  \n\n", "git exited 128"),
        ],
    )
    def test_uses_the_first_line_or_the_exit_code(self, stderr, expected):
        # Arrange
        res = mod.Result(128, "", stderr)
        # Act
        result = mod.error_line(res)
        # Assert
        assert result == expected


class TestMain:
    def test_prints_the_commits_and_the_merge_count(self):
        # Arrange
        stub = Stub(mod.Result(0, log_text(record(1), record(2)), ""), mod.Result(0, "3\n", ""))
        # Act
        code = mod.main(["/r", TARGET, SOURCE], stub.deps())
        # Assert
        out = json.loads(stub.out[0])
        assert code == 0
        assert (out["ok"], len(out["commits"]), out["merges"], sizes(out["pages"])) == (True, 2, 3, [2])

    def test_pages_the_most_commits_that_fit_three_calls(self):
        # Arrange
        text = log_text(*[record(i + 1) for i in range(48)])
        stub = Stub(mod.Result(0, text, ""), mod.Result(0, "0\n", ""))
        # Act
        mod.main(["/r", TARGET, SOURCE], stub.deps())
        # Assert
        out = json.loads(stub.out[0])
        assert (len(out["pages"]), sum(sizes(out["pages"]))) == (3, 48)

    def test_lists_more_commits_than_three_calls_hold_without_pages(self):
        # Arrange
        text = log_text(*[record(i + 1) for i in range(49)])
        stub = Stub(mod.Result(0, text, ""), mod.Result(0, "0\n", ""))
        # Act
        code = mod.main(["/r", TARGET, SOURCE], stub.deps())
        # Assert
        out = json.loads(stub.out[0])
        assert (code, len(out["commits"]), out["pages"]) == (0, 49, [])

    def test_hides_ported_patches_and_merges_oldest_first(self):
        # Arrange
        stub = Stub(mod.Result(0, "", ""), mod.Result(0, "0\n", ""))
        # Act
        mod.main(["/r", TARGET, SOURCE], stub.deps())
        # Assert
        assert {"--reverse", "--topo-order", "--no-merges", "--cherry-pick", "--right-only"} <= set(stub.calls[0])
        assert stub.calls[0][-2:] == [f"{TARGET}...{SOURCE}", "--"]

    @pytest.mark.parametrize("argv", [[], ["/r", TARGET], ["/r", "main", SOURCE], ["", TARGET, SOURCE], ["--x"]])
    def test_rejects_bad_arguments_without_running_git(self, argv):
        # Arrange
        stub = Stub()
        # Act
        code = mod.main(argv, stub.deps())
        # Assert
        assert (code, stub.calls, stub.err) == (2, [], [mod.USAGE])

    @pytest.mark.parametrize("before", [[], [mod.Result(0, "", "")]])
    def test_reports_a_git_error_of_either_command(self, before):
        # Arrange
        stub = Stub(*before, mod.Result(128, "", "fatal: bad revision\n"))
        # Act
        code = mod.main(["/r", TARGET, SOURCE], stub.deps())
        # Assert
        assert code == 1
        assert json.loads(stub.out[0]) == {"ok": False, "code": "git-error", "message": "fatal: bad revision"}


class TestEntry:
    def test_passes_the_arguments_after_the_program_name(self, monkeypatch):
        # Arrange
        seen = []
        monkeypatch.setattr(mod.sys, "argv", ["list_commits.py", "/r", TARGET, SOURCE])
        monkeypatch.setattr(mod, "main", lambda argv: seen.append(argv) or 0)
        # Act
        code = mod.entry()
        # Assert
        assert (code, seen) == (0, [["/r", TARGET, SOURCE]])

    def test_returns_the_usage_code_unchanged(self, monkeypatch, capsys):
        # Arrange
        monkeypatch.setattr(mod, "main", lambda argv: 2)
        # Act
        code = mod.entry()
        # Assert
        assert (code, capsys.readouterr().err) == (2, "")

    @pytest.mark.parametrize(
        ("error", "line"),
        [
            (OSError("first\nsecond"), "first"),
            (ValueError(), "ValueError"),
            (RuntimeError("x" * 400), "x" * 300),
        ],
    )
    def test_prints_one_line_for_an_unexpected_error(self, monkeypatch, capsys, error, line):
        # Arrange
        def fail(argv):
            raise error

        monkeypatch.setattr(mod, "main", fail)
        # Act
        code = mod.entry()
        # Assert
        assert (code, capsys.readouterr().err) == (1, f"list-commits: {line}\n")
