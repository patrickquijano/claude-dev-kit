import json

import pytest
from support import load_script

mod = load_script("skills/delete-branches/scripts/list_branches.py")

SEP = "\x1f"


def line(ref, upstream="", track="", date="2026-01-02", subject="subj"):
    return SEP.join([ref, upstream, track, date, subject])


def cands(n):
    return [{"name": f"b{i + 1}", "description": f"d{i + 1}"} for i in range(n)]


def sizes(pages):
    return [len(q["options"]) for call in pages for q in call]


class TestParseTrack:
    @pytest.mark.parametrize(
        ("upstream", "track", "expected"),
        [
            ("origin/x", "[gone]", "upstream gone"),
            ("origin/x", "[ahead 1, behind 2]", "ahead 1, behind 2"),
            ("", "", "no upstream"),
            ("origin/x", "", "in sync with origin/x"),
            ("origin/x", None, "in sync with origin/x"),
        ],
    )
    def test_describes_the_upstream_state(self, upstream, track, expected):
        # Arrange / Act
        result = mod.parse_track(upstream, track)
        # Assert
        assert result == expected


class TestValidPattern:
    @pytest.mark.parametrize("value", ["main", "release/*"])
    def test_accepts_a_name_and_a_glob(self, value):
        # Arrange / Act
        result = mod.valid_pattern(value)
        # Assert
        assert result is True

    @pytest.mark.parametrize("value", ["", "-f", "a'b", "a\nb", "a\x7fb"])
    def test_rejects_empty_a_leading_dash_a_quote_and_a_control_character(self, value):
        # Arrange / Act
        result = mod.valid_pattern(value)
        # Assert
        assert result is False


class TestIsProtected:
    @pytest.mark.parametrize(
        ("name", "patterns"),
        [("main", ["develop", "main"]), ("release/1.2/rc", ["release/*"]), ("v1.0", ["v1.0"]), ("a-b-c", ["a*b*c"])],
    )
    def test_matches_an_exact_name_or_a_glob(self, name, patterns):
        # Arrange / Act
        result = mod.is_protected(name, patterns)
        # Assert
        assert result is True

    @pytest.mark.parametrize(
        ("name", "patterns"),
        [("mainline", ["main"]), ("feat/x", ["release/*"]), ("v1x0", ["v1.0*"]), ("ab", ["a*b*b"]), ("x", [])],
    )
    def test_does_not_match_a_different_or_partial_name_and_treats_regex_characters_literally(self, name, patterns):
        # Arrange / Act
        result = mod.is_protected(name, patterns)
        # Assert
        assert result is False


class TestPageCandidates:
    def test_returns_no_pages_for_no_candidates(self):
        # Arrange / Act
        result = mod.page_candidates([], "Local")
        # Assert
        assert result == []

    def test_adds_a_keep_all_option_to_a_single_candidate(self):
        # Arrange / Act
        result = mod.page_candidates(cands(1), "Local")
        # Assert
        assert [o["label"] for o in result[0][0]["options"]] == ["b1", "Keep all"]

    def test_splits_9_candidates_into_4_3_2_in_one_call(self):
        # Arrange / Act
        result = mod.page_candidates(cands(9), "Remote")
        # Assert
        assert (len(result), sizes(result)) == (1, [4, 3, 2])

    def test_never_leaves_a_1_option_question_and_caps_a_call_at_4_questions(self):
        # Arrange / Act
        result = mod.page_candidates(cands(18), "Local")
        # Assert
        assert ([len(c) for c in result], all(2 <= n <= 4 for n in sizes(result)), sum(sizes(result))) == (
            [4, 1],
            True,
            18,
        )

    def test_labels_each_question_with_its_page(self):
        # Arrange / Act
        result = mod.page_candidates(cands(5), "Local")
        # Assert
        assert [(q["header"], q["multiSelect"]) for q in result[0]] == [("Local 1/2", True), ("Local 2/2", True)]


class TestParseRefLines:
    def test_strips_the_prefix_and_describes_a_local_branch(self):
        # Arrange
        text = line("refs/heads/feat/a", "origin/feat/a", "[gone]")
        # Act
        result = mod.parse_ref_lines(text, "refs/heads/", True)
        # Assert
        assert result == [{"name": "feat/a", "description": "upstream gone; 2026-01-02 subj"}]

    def test_describes_a_remote_branch_without_a_tracking_state(self):
        # Arrange
        text = line("refs/remotes/origin/x")
        # Act
        result = mod.parse_ref_lines(text, "refs/remotes/origin/", False)
        # Assert
        assert result == [{"name": "x", "description": "2026-01-02 subj"}]

    def test_drops_the_remote_head_and_refs_outside_the_prefix(self):
        # Arrange
        text = "\n".join(
            [line("refs/remotes/origin/HEAD"), line("refs/remotes/other/x"), line("refs/remotes/origin/b")]
        )
        # Act
        result = mod.parse_ref_lines(text, "refs/remotes/origin/", False)
        # Assert
        assert [c["name"] for c in result] == ["b"]

    def test_sorts_by_name(self):
        # Arrange
        text = "\n".join([line("refs/heads/b"), line("refs/heads/a")])
        # Act
        result = mod.parse_ref_lines(text, "refs/heads/", True)
        # Assert
        assert [c["name"] for c in result] == ["a", "b"]

    @pytest.mark.parametrize("text", ["", None])
    def test_returns_nothing_for_empty_input(self, text):
        # Arrange / Act
        result = mod.parse_ref_lines(text, "refs/heads/", True)
        # Assert
        assert result == []


def run(argv, stdout="", status=0, stderr=""):
    logs, errors, calls = [], [], []

    def fake_run(args):
        calls.append(list(args))
        return mod.Result(status, stdout, stderr)

    code = mod.main(argv, mod.Deps(fake_run, logs.append, errors.append))
    return code, (json.loads(logs[0]) if logs else None), errors, calls


class TestMain:
    def test_lists_candidates_excludes_protected_and_skips_unsafe_names(self):
        # Arrange
        stdout = "\n".join([line("refs/heads/main"), line("refs/heads/feat/a"), line("refs/heads/it's")])
        # Act
        code, out, _errors, _calls = run(["/r", "local", "--protected", "main"], stdout)
        # Assert
        assert (code, [c["name"] for c in out["candidates"]], out["excluded"], [s["name"] for s in out["skipped"]]) == (
            0,
            ["feat/a"],
            ["main"],
            ["it's"],
        )

    def test_lists_remote_branches_without_a_local_only_description(self):
        # Arrange
        stdout = line("refs/remotes/origin/x")
        # Act
        code, out, _errors, calls = run(["/r", "remote", "origin"], stdout)
        # Assert
        assert (code, out["candidates"][0]["description"], calls[0][-1]) == (
            0,
            "2026-01-02 subj",
            "refs/remotes/origin/",
        )

    def test_exits_1_with_git_error_on_a_git_failure(self):
        # Arrange
        argv = ["/r", "local"]
        # Act
        code, out, _errors, _calls = run(argv, "", 128, "fatal: not a git repository\n")
        # Assert
        assert (code, out) == (1, {"ok": False, "code": "git-error", "message": "fatal: not a git repository"})

    @pytest.mark.parametrize(
        "argv",
        [
            ["/r", "local", "--protected", "a'; rm -rf /; '"],
            ["/r", "local", "--protected", "--force"],
            ["/r", "local", "--protected", "a\nb"],
        ],
    )
    def test_exits_2_on_a_protected_value_with_a_quote_a_leading_dash_or_a_newline(self, argv):
        # Arrange / Act
        code, _out, errors, calls = run(argv)
        # Assert
        assert (code, len(calls), len(errors)) == (2, 0, 1)

    @pytest.mark.parametrize(
        "argv",
        [["/r", "remote"], ["/r", "both"], ["/r", "local", "--protected"], ["/r"], [], ["/r", "local", "a", "b"]],
    )
    def test_exits_2_on_a_missing_remote_an_unknown_mode_a_dangling_flag_or_extra_arguments(self, argv):
        # Arrange / Act
        code, _out, errors, _calls = run(argv)
        # Assert
        assert (code, "usage" in errors[0]) == (2, True)
