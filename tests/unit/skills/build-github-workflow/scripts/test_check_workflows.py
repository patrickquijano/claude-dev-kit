import json

import pytest
from support import load_script

mod = load_script("skills/build-github-workflow/scripts/check_workflows.py")

P = ".github/workflows/ci.yml"
SHA = "a" * 40
CLEAN = (
    "permissions:\n  contents: read\njobs:\n  a:\n    timeout-minutes: 5\n    steps:\n"
    f"      - uses: actions/checkout@{SHA} # v4.2.2\n"
)
DATA = json.dumps({"permissions": {}, "jobs": {"a": {"timeout-minutes": 5}}})


def runner(table):
    """Stub runner: `table` maps a command to its result; an unlisted command is not installed."""

    def run(cmd, _args, _text, _timeout):
        return table.get(cmd, mod.RunResult(error=FileNotFoundError(cmd)))

    return run


def ok(stdout):
    return mod.RunResult(0, stdout, "")


def deps_for(table, files=None, out=None):
    out = out if out is not None else {"logs": [], "errors": []}
    files = files or {}
    return mod.Deps(files.__getitem__, lambda: "/repo", runner(table), out["logs"].append, out["errors"].append)


class TestParseYaml:
    def test_returns_the_parsed_data_from_the_first_converter(self):
        # Arrange
        deps = deps_for({"yq": ok('{"name":"ci"}')})
        # Act
        res = mod.parse_yaml("name: ci", deps)
        # Assert
        assert res == {"status": "pass", "data": {"name": "ci"}}

    def test_falls_through_a_converter_without_pyyaml_to_the_next_one(self):
        # Arrange
        deps = deps_for({"python3": mod.RunResult(1, "", "No module named yaml"), "ruby": ok('{"a":1}')})
        # Act
        res = mod.parse_yaml("a: 1", deps)
        # Assert
        assert res["status"] == "pass"

    def test_fails_with_the_first_stderr_line_on_a_syntax_error(self):
        # Arrange
        deps = deps_for({"yq": mod.RunResult(1, "", "bad yaml\nmore")})
        # Act
        res = mod.parse_yaml("a: [", deps)
        # Assert
        assert res == {"status": "fail", "error": "bad yaml"}

    def test_falls_through_a_converter_that_fails_for_a_tool_reason(self):
        # Arrange
        tool_error = mod.RunResult(1, "", "TypeError: Object of type date is not JSON serializable")
        deps = deps_for({"python3": tool_error, "ruby": ok('{"a":1}')})
        # Act
        res = mod.parse_yaml("a: 2026-01-01", deps)
        # Assert
        assert res == {"status": "pass", "data": {"a": 1}}

    def test_falls_through_a_converter_that_rejects_its_flags(self):
        # Arrange
        usage = mod.RunResult(2, "", "usage: yq [-h]\nyq: error: unrecognized arguments: -o=json")
        deps = deps_for({"yq": usage, "ruby": ok('{"a":1}')})
        # Act
        res = mod.parse_yaml("a: 1", deps)
        # Assert
        assert res["status"] == "pass"

    def test_is_unverified_when_no_converter_is_installed(self):
        # Arrange
        deps = deps_for({})
        # Act
        res = mod.parse_yaml("a: 1", deps)
        # Assert
        assert res == {"status": "unverified"}

    def test_fails_when_the_converter_output_is_not_json(self):
        # Arrange
        deps = deps_for({"yq": ok("nope")})
        # Act
        res = mod.parse_yaml("a: 1", deps)
        # Assert
        assert res == {"status": "fail", "error": "converter output is not JSON"}


class TestCheckPins:
    def test_flags_a_tag_pin(self):
        # Arrange
        text = "      - uses: actions/checkout@v4\n"
        # Act
        findings = mod.check_pins(P, text)
        # Assert
        assert (len(findings), findings[0]["line"]) == (1, 1)

    def test_flags_a_sha_without_a_tag_comment(self):
        # Arrange
        text = f"      - uses: actions/checkout@{SHA} # v4\n"
        # Act
        findings = mod.check_pins(P, text)
        # Assert
        assert "comment" in findings[0]["message"]

    def test_accepts_a_sha_with_an_exact_tag_comment_a_local_call_and_docker(self):
        # Arrange
        text = f"- uses: actions/checkout@{SHA} # v4.2.2\n- uses: ./.github/actions/x\n- uses: docker://alpine:3\n"
        # Act
        findings = mod.check_pins(P, text)
        # Assert
        assert findings == []

    def test_ignores_lines_that_are_not_uses(self):
        # Arrange
        text = "      run: echo uses: actions/checkout@v4\n"
        # Act
        findings = mod.check_pins(P, text)
        # Assert
        assert findings == []

    def test_flags_a_reference_without_an_at_sign(self):
        # Arrange
        text = "      - uses: actions/checkout\n"
        # Act
        findings = mod.check_pins(P, text)
        # Assert
        assert findings[0]["message"] == "`actions/checkout` is not pinned to a commit SHA"


class TestCheckRunners:
    def test_flags_a_latest_runner_label(self):
        # Arrange
        text = "    runs-on: ubuntu-latest\n"
        # Act
        findings = mod.check_runners(P, text)
        # Assert
        assert findings[0]["check"] == "runners"

    def test_flags_a_latest_label_in_a_matrix_list(self):
        # Arrange
        text = "        os: [windows-latest, macos-latest]\n"
        # Act
        findings = mod.check_runners(P, text)
        # Assert
        assert len(findings) == 1

    def test_accepts_a_resolved_label(self):
        # Arrange
        text = "    runs-on: ubuntu-24.04\n"
        # Act
        findings = mod.check_runners(P, text)
        # Assert
        assert findings == []

    def test_ignores_a_comment(self):
        # Arrange
        text = "    # was ubuntu-latest\n"
        # Act
        findings = mod.check_runners(P, text)
        # Assert
        assert findings == []


class TestCheckInjection:
    def test_flags_event_data_inside_a_run_block(self):
        # Arrange
        text = '      - run: |\n          echo "${{ github.event.pull_request.title }}"\n'
        # Act
        findings = mod.check_injection(P, text)
        # Assert
        assert findings[0]["line"] == 2

    @pytest.mark.parametrize(
        "text",
        [
            "      - run: echo ${{ github.head_ref }}\n",
            '      - run: echo "${{ inputs.name }}"\n',
            '      - run: echo "${{ github.event.inputs.name }}"\n',
        ],
    )
    def test_flags_head_ref_and_inputs_in_a_one_line_run(self, text):
        # Arrange / Act
        findings = mod.check_injection(P, text)
        # Assert
        assert len(findings) == 1

    def test_accepts_the_value_passed_through_env(self):
        # Arrange
        text = '      - env:\n          T: ${{ github.event.pull_request.title }}\n        run: echo "$T"\n'
        # Act
        findings = mod.check_injection(P, text)
        # Assert
        assert findings == []

    def test_accepts_env_after_a_block_run_in_the_same_step(self):
        # Arrange
        text = (
            '      - run: |\n          echo "$T"\n        env:\n          T: ${{ github.event.pull_request.title }}\n'
        )
        # Act
        findings = mod.check_injection(P, text)
        # Assert
        assert findings == []

    def test_still_flags_the_script_lines_of_a_block_run_followed_by_env(self):
        # Arrange
        text = (
            '      - run: |\n          echo "${{ github.head_ref }}"\n        env:\n'
            "          T: ${{ github.event.pull_request.title }}\n"
        )
        # Act
        findings = mod.check_injection(P, text)
        # Assert
        assert [f["line"] for f in findings] == [2]

    def test_accepts_a_safe_context_inside_run(self):
        # Arrange
        text = "      - run: echo ${{ github.sha }}\n"
        # Act
        findings = mod.check_injection(P, text)
        # Assert
        assert findings == []


class TestRunLines:
    def test_returns_the_inline_value_and_the_block_lines_with_line_numbers(self):
        # Arrange
        text = "- run: a\n- run: |\n    b\n    c\nnext: d\n"
        # Act
        lines = mod.run_lines(text)
        # Assert
        assert lines == [(1, "a"), (3, "    b"), (4, "    c")]

    def test_returns_nothing_without_a_run_key(self):
        # Arrange
        text = "name: x\nuses: y\n"
        # Act
        lines = mod.run_lines(text)
        # Assert
        assert lines == []


class TestCheckStructure:
    def test_flags_missing_permissions_and_a_missing_timeout(self):
        # Arrange
        text = "jobs:\n  build:\n    runs-on: x\n"
        data = {"jobs": {"build": {"steps": []}}}
        # Act
        findings = mod.check_structure(P, text, data)
        # Assert
        assert [f["check"] for f in findings] == ["permissions", "timeouts"]
        assert findings[1]["line"] == 2

    def test_accepts_permissions_and_a_timeout(self):
        # Arrange
        data = {"permissions": {}, "jobs": {"build": {"timeout-minutes": 5}}}
        # Act
        findings = mod.check_structure(P, "", data)
        # Assert
        assert findings == []

    def test_skips_a_caller_job_that_uses_a_reusable_workflow(self):
        # Arrange
        data = {"permissions": {}, "jobs": {"call": {"uses": "./.github/workflows/r.yml"}}}
        # Act
        findings = mod.check_structure(P, "", data)
        # Assert
        assert findings == []

    def test_returns_nothing_for_a_non_object_document(self):
        # Arrange
        data = None
        # Act
        findings = mod.check_structure(P, "", data)
        # Assert
        assert findings == []

    def test_reports_line_1_for_a_job_missing_from_the_text(self):
        # Arrange
        data = {"permissions": {}, "jobs": {"ghost": {}}}
        # Act
        findings = mod.check_structure(P, "other: 1\n", data)
        # Assert
        assert findings[0]["line"] == 1


class TestRunActionlint:
    def test_passes_on_null_output(self):
        # Arrange
        deps = deps_for({"actionlint": ok("null")})
        # Act
        res = mod.run_actionlint([P], deps)
        # Assert
        assert res == {"status": "pass", "findings": []}

    def test_fails_with_a_finding_per_reported_error(self):
        # Arrange
        out = json.dumps([{"filepath": P, "line": 3, "message": "bad"}])
        deps = deps_for({"actionlint": mod.RunResult(1, out, "")})
        # Act
        res = mod.run_actionlint([P], deps)
        # Assert
        assert (res["status"], res["findings"][0]["line"]) == ("fail", 3)

    def test_fails_with_the_first_stderr_line_when_actionlint_crashes_with_empty_output(self):
        # Arrange
        deps = deps_for({"actionlint": mod.RunResult(2, "", "unknown flag\nusage: …")})
        # Act
        res = mod.run_actionlint([P], deps)
        # Assert
        assert (res["status"], res["findings"][0]["message"]) == ("fail", "unknown flag")

    def test_passes_on_empty_output_with_a_zero_exit(self):
        # Arrange
        deps = deps_for({"actionlint": ok("")})
        # Act
        res = mod.run_actionlint([P], deps)
        # Assert
        assert res == {"status": "pass", "findings": []}

    def test_reports_not_installed_when_the_binary_is_missing(self):
        # Arrange
        deps = deps_for({})
        # Act
        res = mod.run_actionlint([P], deps)
        # Assert
        assert res == {"status": "not installed", "findings": []}

    def test_raises_on_another_spawn_error(self):
        # Arrange
        deps = deps_for({"actionlint": mod.RunResult(error=PermissionError("boom"))})
        # Act / Assert
        with pytest.raises(PermissionError, match="boom"):
            mod.run_actionlint([P], deps)


class TestMain:
    def test_exits_0_with_ok_and_verified_for_a_clean_file(self):
        # Arrange
        out = {"logs": [], "errors": []}
        deps = deps_for({"yq": ok(DATA), "actionlint": ok("null")}, {"/repo/ci.yml": CLEAN}, out)
        # Act
        code = mod.main(["ci.yml"], deps)
        # Assert
        assert code == 0
        assert json.loads(out["logs"][0]) == {
            "ok": True,
            "verified": True,
            "actionlint": "pass",
            "yaml": "pass",
            "findings": [],
        }

    def test_reports_verified_false_when_actionlint_is_missing(self):
        # Arrange
        out = {"logs": [], "errors": []}
        deps = deps_for({"yq": ok(DATA)}, {"/repo/ci.yml": CLEAN}, out)
        # Act
        mod.main(["ci.yml"], deps)
        # Assert
        assert json.loads(out["logs"][0])["verified"] is False

    def test_exits_1_with_the_findings_for_a_bad_pin(self):
        # Arrange
        out = {"logs": [], "errors": []}
        files = {"/repo/ci.yml": "      - uses: actions/checkout@v4\n"}
        deps = deps_for({"yq": ok(DATA), "actionlint": ok("null")}, files, out)
        # Act
        code = mod.main(["ci.yml"], deps)
        # Assert
        assert code == 1
        assert json.loads(out["logs"][0])["findings"][0]["check"] == "pins"

    def test_exits_2_with_usage_when_no_file_is_given(self):
        # Arrange
        out = {"logs": [], "errors": []}
        deps = deps_for({}, {}, out)
        # Act
        code = mod.main([], deps)
        # Assert
        assert code == 2
        assert "usage" in out["errors"][0]

    def test_raises_for_a_path_outside_the_working_directory(self):
        # Arrange
        deps = deps_for({})
        # Act / Assert
        with pytest.raises(ValueError, match="outside the working directory"):
            mod.main(["../etc/passwd"], deps)
