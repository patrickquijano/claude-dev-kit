import json

import pytest
from support import load_script

mod = load_script("skills/push-tags/scripts/tag_diff.py")

A = "a" * 40
B = "b" * 40
C = "c" * 40


class TestParseRefs:
    def test_maps_a_lightweight_tag_to_its_sha(self):
        # Arrange / Act
        result = mod.parse_refs(f"{A} refs/tags/v1.0.0\n")
        # Assert
        assert result == {"v1.0.0": A}

    def test_prefers_the_peeled_commit_over_the_tag_object_for_an_annotated_tag(self):
        # Arrange / Act
        result = mod.parse_refs(f"{B} refs/tags/v2.0.0\n{C} refs/tags/v2.0.0^{{}}\n")
        # Assert
        assert result == {"v2.0.0": C}

    def test_ignores_a_peeled_line_that_comes_first_and_never_lists_it_as_a_name(self):
        # Arrange / Act
        result = mod.parse_refs(f"{C} refs/tags/v2.0.0^{{}}\n{B} refs/tags/v2.0.0\n")
        # Assert
        assert list(result) == ["v2.0.0"]
        assert result["v2.0.0"] == C

    def test_reads_crlf_lines_and_slashed_tag_names(self):
        # Arrange / Act
        result = mod.parse_refs(f"{A} refs/tags/rel/1.0\r\n")
        # Assert
        assert result == {"rel/1.0": A}

    @pytest.mark.parametrize("text", [f"{A} refs/heads/main\n\n", "", None])
    def test_skips_non_tag_refs_and_blank_input(self, text):
        # Arrange / Act
        result = mod.parse_refs(text)
        # Assert
        assert result == {}


class TestDiffTags:
    def test_lists_local_only_tags_as_unpushed_sorted(self):
        # Arrange
        local = {"v2": B, "v1": A}
        # Act
        result = mod.diff_tags(local, {})
        # Assert
        assert result["unpushed"] == [{"tag": "v1", "commit": A}, {"tag": "v2", "commit": B}]

    def test_reports_a_same_name_different_commit_tag_as_a_mismatch_not_unpushed(self):
        # Arrange / Act
        result = mod.diff_tags({"v1": A}, {"v1": B})
        # Assert
        assert result["unpushed"] == []
        assert result["mismatches"] == [{"tag": "v1", "local": A, "remote": B}]
        assert result["remoteTags"] == ["v1"]

    def test_treats_an_identical_tag_as_neither_unpushed_nor_mismatched(self):
        # Arrange / Act
        result = mod.diff_tags({"v1": A}, {"v1": A})
        # Assert
        assert [result["unpushed"], result["mismatches"]] == [[], []]

    def test_ignores_remote_only_tags_for_unpushed(self):
        # Arrange / Act
        result = mod.diff_tags({}, {"old": A})
        # Assert
        assert result["unpushed"] == []
        assert result["remoteTags"] == ["old"]


def harness(runs):
    out = {"logs": [], "errors": [], "calls": []}
    queue = list(runs)

    def run(args):
        out["calls"].append(list(args))
        return queue.pop(0)

    return out, mod.Deps(run, out["logs"].append, out["errors"].append)


class TestMain:
    def test_prints_the_diff_json_and_exits_0(self):
        # Arrange
        out, deps = harness([mod.Result(0, f"{A} refs/tags/v1\n", ""), mod.Result(0, "", "")])
        # Act
        code = mod.main(["/r", "origin"], deps)
        # Assert
        assert code == 0
        assert json.loads(out["logs"][0]) == {
            "ok": True,
            "unpushed": [{"tag": "v1", "commit": A}],
            "mismatches": [],
            "remoteTags": [],
        }
        assert out["calls"][0] == ["-C", "/r", "show-ref", "--tags", "--dereference"]
        assert out["calls"][1] == ["-C", "/r", "ls-remote", "--tags", "origin"]

    def test_treats_show_ref_exit_1_with_no_output_as_no_local_tags(self):
        # Arrange
        out, deps = harness([mod.Result(1, "", ""), mod.Result(0, "", "")])
        # Act
        code = mod.main(["/r", "origin"], deps)
        # Assert
        assert code == 0
        assert json.loads(out["logs"][0])["unpushed"] == []

    def test_exits_1_with_remote_error_and_the_first_stderr_line_when_ls_remote_fails(self):
        # Arrange
        out, deps = harness(
            [mod.Result(0, "", ""), mod.Result(128, "", "\nfatal: unable to access\nmore\n")],
        )
        # Act
        code = mod.main(["/r", "origin"], deps)
        # Assert
        assert code == 1
        assert json.loads(out["logs"][0]) == {"ok": False, "code": "remote-error", "message": "fatal: unable to access"}

    def test_exits_1_when_show_ref_fails_for_another_reason(self):
        # Arrange
        out, deps = harness([mod.Result(128, "", "fatal: not a git repository\n")])
        # Act
        code = mod.main(["/r", "origin"], deps)
        # Assert
        assert code == 1
        assert json.loads(out["logs"][0])["message"] == "fatal: not a git repository"

    def test_exits_1_with_a_fallback_message_when_git_fails_with_no_stderr(self):
        # Arrange
        out, deps = harness([mod.Result(0, "", ""), mod.Result(5, "", "")])
        # Act
        code = mod.main(["/r", "origin"], deps)
        # Assert
        assert code == 1
        assert json.loads(out["logs"][0])["message"] == "git exited 5"

    @pytest.mark.parametrize("argv", [[], ["/r"], ["/r", ""], ["", "origin"], ["/r", "origin", "x"]])
    def test_exits_2_with_usage_for_missing_or_empty_arguments(self, argv):
        # Arrange
        out, deps = harness([])
        # Act
        code = mod.main(argv, deps)
        # Assert
        assert code == 2
        assert out["errors"] == [mod.USAGE]

    def test_exits_2_without_a_git_call_for_an_option_like_remote(self):
        # Arrange
        out, deps = harness([])
        # Act
        code = mod.main(["/r", "--upload-pack=x"], deps)
        # Assert
        assert code == 2
        assert out["calls"] == []
