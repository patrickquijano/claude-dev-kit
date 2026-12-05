import json

import pytest
from support import load_script

mod = load_script("skills/build-github-action/scripts/check_action.py")

GOOD = {
    "name": "x",
    "description": "d",
    "author": "me",
    "inputs": {"who": {"description": "w", "required": False, "default": "a"}},
    "outputs": {"out-put": {"description": "o"}},
    "runs": {"using": "composite", "steps": []},
}


def runner(table):
    def run(cmd, _args, _text, _timeout):
        return table.get(cmd, mod.RunResult(error=True))

    return run


def ok(stdout):
    return mod.RunResult(0, stdout, "")


def checks(findings):
    return [f["check"] for f in findings]


def deps_for(table=None, files=None, out=None):
    out = out if out is not None else {"logs": [], "errors": []}
    files = files or {}

    def read_file(path):
        if path not in files:
            raise FileNotFoundError(path)
        return files[path]

    return mod.Deps(read_file, lambda: "/repo", runner(table or {}), out["logs"].append, out["errors"].append)


class TestParseYaml:
    def test_returns_the_parsed_data(self):
        # Arrange
        deps = deps_for({"yq": ok('{"a":1}')})
        # Act
        res = mod.parse_yaml("a: 1", deps)
        # Assert
        assert res == {"status": "pass", "data": {"a": 1}}

    def test_falls_through_a_converter_without_pyyaml(self):
        # Arrange
        no_yaml = mod.RunResult(1, "", "No module named yaml")
        deps = deps_for({"python3": no_yaml, "ruby": ok("{}")})
        # Act
        res = mod.parse_yaml("", deps)
        # Assert
        assert res["status"] == "pass"

    def test_fails_on_a_syntax_error(self):
        # Arrange
        deps = deps_for({"yq": mod.RunResult(1, "", "bad\nmore")})
        # Act
        res = mod.parse_yaml("a: [", deps)
        # Assert
        assert res == {"status": "fail", "error": "bad"}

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

    def test_is_unverified_without_a_converter(self):
        # Arrange
        deps = deps_for({})
        # Act
        res = mod.parse_yaml("a: 1", deps)
        # Assert
        assert res == {"status": "unverified"}

    def test_fails_when_the_converter_output_is_not_json(self):
        # Arrange
        deps = deps_for({"yq": ok("not json")})
        # Act
        res = mod.parse_yaml("a: 1", deps)
        # Assert
        assert res == {"status": "fail", "error": "converter output is not JSON"}


class TestCheckMetadata:
    def test_accepts_a_complete_action(self):
        # Arrange
        data = GOOD
        # Act
        findings = mod.check_metadata(data)
        # Assert
        assert findings == []

    def test_accepts_a_node_action_with_main_and_a_docker_action_with_image(self):
        # Arrange
        node = {**GOOD, "runs": {"using": "node20", "main": "dist/index.js"}}
        docker = {**GOOD, "runs": {"using": "docker", "image": "Dockerfile"}}
        # Act
        findings = [*mod.check_metadata(node), *mod.check_metadata(docker)]
        # Assert
        assert findings == []

    def test_flags_missing_name_description_author_and_runs_using(self):
        # Arrange
        data = {}
        # Act
        findings = mod.check_metadata(data)
        # Assert
        assert checks(findings) == ["metadata", "metadata", "metadata", "runs"]

    def test_flags_a_node_action_without_main_and_a_docker_action_without_image(self):
        # Arrange
        node = {**GOOD, "runs": {"using": "node20"}}
        docker = {**GOOD, "runs": {"using": "docker"}}
        # Act
        findings = [*mod.check_metadata(node), *mod.check_metadata(docker)]
        # Assert
        assert len(findings) == 2

    def test_flags_a_bad_input_and_a_bad_output(self):
        # Arrange
        data = {**GOOD, "inputs": {"Bad_Name": {"required": False}}, "outputs": {"o_1": {}}}
        # Act
        findings = mod.check_metadata(data)
        # Assert
        assert (checks(findings).count("inputs"), checks(findings).count("outputs")) == (3, 2)

    def test_flags_a_document_that_is_not_a_mapping(self):
        # Arrange
        data = ["x"]
        # Act
        findings = mod.check_metadata(data)
        # Assert
        assert len(findings) == 1

    def test_flags_an_input_without_required(self):
        # Arrange
        data = {**GOOD, "inputs": {"who": {"description": "w"}}}
        # Act
        findings = mod.check_metadata(data)
        # Assert
        assert [f["message"] for f in findings] == ["input `who` sets no `required`"]


class TestCheckSteps:
    def test_accepts_a_step_with_shell_and_env(self):
        # Arrange
        data = {"runs": {"steps": [{"run": 'echo "$W"', "shell": "sh", "env": {"W": "${{ inputs.who }}"}}]}}
        # Act
        findings = mod.check_steps(data)
        # Assert
        assert findings == []

    def test_ignores_uses_steps(self):
        # Arrange
        data = {"runs": {"steps": [{"uses": "actions/checkout@x"}]}}
        # Act
        findings = mod.check_steps(data)
        # Assert
        assert findings == []

    def test_flags_a_run_without_shell(self):
        # Arrange
        data = {"runs": {"steps": [{"name": "a", "run": "echo"}]}}
        # Act
        findings = mod.check_steps(data)
        # Assert
        assert findings[0]["check"] == "steps"

    def test_flags_an_input_interpolated_into_run(self):
        # Arrange
        data = {"runs": {"steps": [{"run": "echo ${{ inputs.who }}", "shell": "sh"}]}}
        # Act
        findings = mod.check_steps(data)
        # Assert
        assert checks(findings) == ["injection"]

    def test_labels_an_unnamed_step_by_position(self):
        # Arrange
        data = {"runs": {"steps": [{"run": "echo"}]}}
        # Act
        findings = mod.check_steps(data)
        # Assert
        assert "`#1`" in findings[0]["message"]


class TestMain:
    def test_exits_0_for_a_good_action_directory(self):
        # Arrange
        out = {"logs": [], "errors": []}
        deps = deps_for({"yq": ok(json.dumps(GOOD))}, {"/repo/act/action.yml": "x"}, out)
        # Act
        code = mod.main(["act"], deps)
        # Assert
        assert code == 0
        assert json.loads(out["logs"][0]) == {"ok": True, "yaml": "pass", "findings": []}

    def test_exits_0_for_a_directory_holding_action_yaml(self):
        # Arrange
        deps = deps_for({"yq": ok(json.dumps(GOOD))}, {"/repo/act/action.yaml": "x"})
        # Act
        code = mod.main(["act"], deps)
        # Assert
        assert code == 0

    def test_raises_when_a_directory_holds_neither_action_yml_nor_action_yaml(self):
        # Arrange
        deps = deps_for()
        # Act / Assert
        with pytest.raises(FileNotFoundError, match=r"no action\.yml or action\.yaml"):
            mod.main(["act"], deps)

    def test_accepts_an_explicit_action_yaml_without_a_file_finding(self):
        # Arrange
        deps = deps_for({"yq": ok(json.dumps(GOOD))}, {"/repo/act/action.yaml": "x"})
        # Act
        code = mod.main(["act/action.yaml"], deps)
        # Assert
        assert code == 0

    def test_exits_0_for_a_root_level_action_given_as_the_working_directory(self):
        # Arrange
        deps = deps_for({"yq": ok(json.dumps(GOOD))}, {"/repo/action.yml": "x"})
        # Act
        code = mod.main(["."], deps)
        # Assert
        assert code == 0

    def test_raises_for_a_sibling_directory_that_only_shares_the_root_prefix(self):
        # Arrange
        deps = deps_for()
        # Act / Assert
        with pytest.raises(ValueError, match="outside the working directory"):
            mod.main(["../repo-other"], deps)

    def test_flags_a_file_not_named_action_yml(self):
        # Arrange
        out = {"logs": [], "errors": []}
        deps = deps_for({"yq": ok(json.dumps(GOOD))}, {"/repo/act/other.yml": "x"}, out)
        # Act
        code = mod.main(["act/other.yml"], deps)
        # Assert
        assert code == 1
        assert json.loads(out["logs"][0])["findings"][0]["check"] == "file"

    def test_exits_1_when_yaml_cannot_be_verified(self):
        # Arrange
        out = {"logs": [], "errors": []}
        deps = deps_for({}, {"/repo/act/action.yml": "x"}, out)
        # Act
        code = mod.main(["act"], deps)
        # Assert
        assert code == 1
        assert json.loads(out["logs"][0])["yaml"] == "unverified"

    def test_exits_2_with_usage_without_an_argument(self):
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
        deps = deps_for()
        # Act / Assert
        with pytest.raises(ValueError, match="outside the working directory"):
            mod.main(["../x"], deps)
