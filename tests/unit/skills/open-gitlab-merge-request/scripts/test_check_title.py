import json

import pytest
from support import load_script

mod = load_script("skills/open-gitlab-merge-request/scripts/check_title.py")


class TestTitleErrors:
    @pytest.mark.parametrize(
        "title",
        [
            "feat(skills): add pr skill",
            "fix: handle empty diff",
            "refactor(hooks)!: drop legacy entry",
            "feat: " + "a" * 66,
            "fix(skills): handle a-b/c.d paths",
        ],
    )
    def test_accepts_typed_titles_with_and_without_scope_or_breaking_mark(self, title):
        # Arrange / Act
        result = mod.title_errors(title)
        # Assert
        assert result == []

    @pytest.mark.parametrize("title", ["wip: add thing", "add thing", "feat:", "feat(Scope): x", "feat(): x", ": x"])
    def test_rejects_an_unknown_type_a_missing_type_a_missing_description_and_a_bad_scope(self, title):
        # Arrange / Act
        result = mod.title_errors(title)
        # Assert
        assert result != []

    @pytest.mark.parametrize(
        ("title", "expected"),
        [
            ("feat: Add pr skill", ["description must start lowercase"]),
            ("feat: add pr skill.", ["description must not end with a period"]),
            ("feat:  add pr skill", ["description has leading or trailing spaces"]),
        ],
    )
    def test_rejects_an_uppercase_start_a_trailing_period_and_leading_spaces(self, title, expected):
        # Arrange / Act
        result = mod.title_errors(title)
        # Assert
        assert result == expected

    def test_rejects_a_title_over_72_chars(self):
        # Arrange
        title = "feat: " + "a" * 67
        # Act
        result = mod.title_errors(title)
        # Assert
        assert result == ["longer than 72 chars (73)"]

    @pytest.mark.parametrize(
        "title",
        ["fix: it's bad", "fix: a\nb", "fix: use $HOME", "fix: a; b", "fix: run `x`", 'fix: say "x"', "fix: a|b"],
    )
    def test_rejects_quote_newline_dollar_semicolon_backtick_and_pipe(self, title):
        # Arrange / Act
        result = mod.title_errors(title)
        # Assert
        assert "contains control characters or shell metacharacters" in result


def run(argv, stdin):
    out, err = [], []
    code = mod.main(argv, mod.Deps(lambda: stdin, out.append, err.append))
    return code, out, err


class TestMain:
    def test_prints_ok_and_returns_0_for_a_valid_title_from_stdin(self):
        # Arrange / Act
        code, out, _err = run([], "feat(skills): add pr skill")
        # Assert
        assert (code, out) == (0, ['{"ok":true}'])

    def test_strips_one_trailing_newline(self):
        # Arrange / Act
        code, out, _err = run([], "feat: ok\n")
        # Assert
        assert (code, out) == (0, ['{"ok":true}'])

    def test_prints_errors_and_returns_1_for_an_invalid_title(self):
        # Arrange / Act
        code, out, _err = run([], "Feat: nope.")
        # Assert
        assert (code, json.loads(out[0])["ok"]) == (1, False)

    def test_prints_usage_and_returns_2_for_empty_input(self):
        # Arrange / Act
        code, _out, err = run([], "\n")
        # Assert
        assert (code, len(err)) == (2, 1)

    def test_prints_usage_and_returns_2_for_an_argv_title(self):
        # Arrange / Act
        code, _out, err = run(["feat: ok"], "feat: ok")
        # Assert
        assert (code, len(err)) == (2, 1)
