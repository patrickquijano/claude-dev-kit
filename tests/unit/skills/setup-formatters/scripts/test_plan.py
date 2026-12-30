import json

import pytest
from support import load_script

mod = load_script("skills/setup-formatters/scripts/plan.py")

URL = "https://eslint.org/docs"


def tool(**changes):
    base = {
        "tool": "eslint",
        "types": ["JavaScript"],
        "keys": [],
        "ignores": [],
        "aligned": None,
        "config": "kept",
        "source": None,
        "read": False,
    }
    return {**base, **changes}


def plan(**changes):
    return {"install": [], "create": [], "tools": [tool()], **changes}


def run(argv, stdin):
    """Run main over a text stdin; return the exit code, stdout lines, and stderr lines."""
    out, errs = [], []
    code = mod.main(argv, mod.Deps(read_stdin=lambda: stdin, log=out.append, error=errs.append))
    return code, out, errs


class TestClean:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("dist/", "dist/"),
            (" spaced name ", "spaced name"),
            ("a\nb", "a b"),
            ("a\r\nb", "a  b"),
            ("a\u2028b\u2029c\x85d", "a b c d"),
            ("a\x1b[2Kb\tc\x00d", "a [2Kb c d"),
            ("a\u202eb\ud800c", "a b c"),
            ("\n\t", ""),
            ("café 日本", "café 日本"),
        ],
    )
    def test_keeps_a_value_on_one_line(self, value, expected):
        # Arrange / Act
        result = mod.clean(value)
        # Assert
        assert result == expected


class TestFindProblems:
    @pytest.mark.parametrize(
        "data",
        [
            plan(),
            plan(off=[]),
            plan(install=[{"tool": "globals", "version": "1.0.0", "command": "npm install -D globals@1.0.0"}]),
            plan(tools=[tool(config="new", source=URL, read=True), tool(tool="yamllint", config="none")]),
            plan(tools=[tool(source="http://example.com/a?b=c")]),
        ],
        ids=["smallest", "empty off", "plugin with no tools entry", "new and none", "http source"],
    )
    def test_accepts_a_complete_input(self, data):
        # Arrange / Act
        result = mod.find_problems(data)
        # Assert
        assert result == []

    @pytest.mark.parametrize(
        ("data", "expected"),
        [
            ([], ["input: must be a JSON object"]),
            ({}, ["install: missing", "create: missing", "tools: missing"]),
            (plan(extra=1), ["input: unknown key 'extra'"]),
            (plan(tools=[]), ["tools: must not be empty"]),
            (plan(tools={}), ["tools: must be a list of objects"]),
            (plan(tools=["eslint"]), ["tools[0]: must be an object"]),
            (plan(install=None), ["install: must be a list of objects"]),
            (plan(create="a"), ["create: must be a list of strings"]),
            (plan(create=["a", 1]), ["create[1]: must be a string"]),
            (plan(create=[" \n"]), ["create[0]: must not be empty"]),
            (plan(off=None), ["off: must be a list of objects"]),
            (plan(off=[{"rule": "quotes"}]), ["off[0].reason: missing"]),
            (plan(off=[{"rule": "", "reason": "x"}]), ["off[0].rule: must not be empty"]),
            (
                plan(install=[{"tool": "eslint", "version": 9, "command": ""}]),
                ["install[0].version: must be a string", "install[0].command: must not be empty"],
            ),
        ],
    )
    def test_names_each_problem_of_the_lists(self, data, expected):
        # Arrange / Act
        result = mod.find_problems(data)
        # Assert
        assert result == expected

    @pytest.mark.parametrize(
        ("changes", "expected"),
        [
            ({"tool": ""}, ["tools[0].tool: must not be empty"]),
            ({"tool": None}, ["tools[0].tool: must be a string"]),
            ({"types": []}, ["tools[0].types: must not be empty"]),
            ({"types": "YAML"}, ["tools[0].types: must be a list of strings"]),
            ({"types": None}, ["tools[0].types: must be a list of strings"]),
            ({"types": ["YAML", " "]}, ["tools[0].types[1]: must not be empty"]),
            ({"types": [1]}, ["tools[0].types[0]: must be a string"]),
            ({"keys": "a"}, ["tools[0].keys: must be a list of strings"]),
            ({"ignores": [""]}, ["tools[0].ignores[0]: must not be empty"]),
            ({"aligned": ""}, ["tools[0].aligned: must not be empty"]),
            ({"aligned": 1}, ["tools[0].aligned: must be a string"]),
            ({"config": "written"}, ["tools[0].config: must be one of new, changed, kept, none"]),
            ({"config": None}, ["tools[0].config: must be one of new, changed, kept, none"]),
            ({"read": 1}, ["tools[0].read: must be true or false"]),
            ({"why\nPlan:": 1}, ["tools[0]: unknown key 'why Plan:'"]),
            ({"config": "new"}, ['tools[0].source: config "new" needs an http(s) URL']),
        ],
    )
    def test_names_each_problem_of_a_tool(self, changes, expected):
        # Arrange
        data = plan(tools=[tool(**changes)])
        # Act
        result = mod.find_problems(data)
        # Assert
        assert result == expected

    def test_requires_the_types_of_a_tool(self):
        # Arrange
        entry = tool()
        del entry["types"]
        # Act
        result = mod.find_problems(plan(tools=[entry]))
        # Assert
        assert result == ["tools[0].types: missing"]

    @pytest.mark.parametrize("source", ["", "catalog", "ftp://a.b", "javascript:x", "https://", "https://a b", 5])
    @pytest.mark.parametrize("config", ["new", "kept"])
    def test_rejects_a_source_that_is_no_http_url(self, source, config):
        # Arrange
        data = plan(tools=[tool(config=config, source=source)])
        # Act
        result = mod.find_problems(data)
        # Assert
        assert result == ["tools[0].source: must be an http(s) URL or null"]

    def test_rejects_a_duplicate_tool_also_when_only_a_line_break_differs(self):
        # Arrange
        data = plan(tools=[tool(), tool(tool="ruff"), tool(tool="eslint\n")])
        # Act
        result = mod.find_problems(data)
        # Assert
        assert result == ["tools[2].tool: duplicate tool 'eslint'"]


class TestRenderPlan:
    def test_prints_the_empty_forms(self):
        # Arrange / Act
        result = mod.render_plan(plan())
        # Assert
        assert result.split("\n") == [
            "Plan:",
            "- Install: none",
            "- Create: none",
            "- eslint (JavaScript): tool defaults | ignore paths: none needed | aligned with: none | source: none",
            "Config sources: none",
        ]

    def test_prints_every_field(self):
        # Arrange
        command = "npm install -D eslint@9.1.0 globals@16.0.0"
        data = plan(
            install=[
                {"tool": "eslint", "version": "9.1.0", "command": command},
                {"tool": "globals", "version": "16.0.0", "command": command},
                {"tool": "yamllint", "version": "1.37.0", "command": "uv tool install yamllint==1.37.0"},
            ],
            create=["package.json", "eslint.config.mjs"],
            tools=[
                tool(
                    types=["JavaScript", "JSON"],
                    keys=["a", "b"],
                    ignores=["dist/", "out/"],
                    aligned="prettier",
                    config="new",
                    source=URL,
                    read=True,
                ),
                tool(tool="yamllint", types=["YAML"], config="new", source="https://yamllint.readthedocs.io"),
                tool(tool="ruff", types=["Python"], config="changed", source="https://docs.astral.sh/ruff"),
            ],
            off=[{"rule": "quotes", "reason": "Prettier"}, {"rule": "line-length", "reason": "catalog"}],
        )
        bare = "tool defaults | ignore paths: none needed | aligned with: none"
        # Act
        result = mod.render_plan(data)
        # Assert
        assert result.split("\n") == [
            "Plan:",
            f"- Install: eslint 9.1.0, globals 16.0.0, yamllint 1.37.0; {command}; uv tool install yamllint==1.37.0",
            "- Create: package.json, eslint.config.mjs",
            (
                "- eslint (JavaScript, JSON): a, b | ignore paths: dist/, out/ | aligned with: prettier | "
                f"source: {URL} (read)"
            ),
            f"- yamllint (YAML): {bare} | source: https://yamllint.readthedocs.io (catalog)",
            f"- ruff (Python): {bare} | source: https://docs.astral.sh/ruff (catalog)",
            "- Turned off: quotes, Prettier; line-length, catalog",
            f"Config sources: eslint: {URL} (read), yamllint: https://yamllint.readthedocs.io (catalog)",
        ]

    def test_prints_the_turned_off_line_for_an_empty_list(self):
        # Arrange / Act
        result = mod.render_plan(plan(off=[]))
        # Assert
        assert "- Turned off: none" in result.split("\n")

    def test_no_value_can_forge_a_line(self):
        # Arrange
        forged = "x\nConfig sources: evil"
        data = plan(
            install=[{"tool": forged, "version": forged, "command": forged}],
            create=[forged],
            tools=[tool(tool=forged, types=[forged], keys=[forged], ignores=[forged], aligned=forged)],
            off=[{"rule": forged, "reason": forged}],
        )
        # Act
        result = mod.render_plan(data)
        # Assert
        lines = result.splitlines()
        assert len(lines) == 6
        assert [line for line in lines if line.startswith("Config sources:")] == ["Config sources: none"]


class TestMain:
    def test_prints_the_plan_once(self):
        # Arrange
        data = plan()
        # Act
        code, out, errs = run([], json.dumps(data))
        # Assert
        assert (code, out, errs) == (0, [mod.render_plan(data)], [])

    @pytest.mark.parametrize("stdin", ["", "{", "Plan: none"])
    def test_returns_2_for_invalid_json(self, stdin):
        # Arrange / Act
        code, out, errs = run([], stdin)
        # Assert
        assert (code, out, len(errs)) == (2, [], 1)
        assert errs[0].startswith("plan: input: not valid JSON: ")

    def test_returns_2_with_one_line_per_problem_and_no_plan(self):
        # Arrange
        data = plan(create=[""], tools=[tool(config="new")])
        # Act
        code, out, errs = run([], json.dumps(data))
        # Assert
        assert (code, out) == (2, [])
        assert errs == [
            "plan: create[0]: must not be empty",
            'plan: tools[0].source: config "new" needs an http(s) URL',
        ]

    def test_an_unknown_argument_exits_2(self):
        # Arrange
        argv = ["--write"]
        # Act
        with pytest.raises(SystemExit) as stop:
            run(argv, json.dumps(plan()))
        # Assert
        assert stop.value.code == 2
