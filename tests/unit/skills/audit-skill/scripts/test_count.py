import json

import pytest
from support import load_script

mod = load_script("skills/audit-skill/scripts/count.py")


class TestIsSafePath:
    @pytest.mark.parametrize("path", ["/a/b/SKILL.md", "/x/my-skill_1/refs/a.md"])
    def test_accepts_an_absolute_path_of_safe_characters(self, path):
        # Arrange / Act
        result = mod.is_safe_path(path)
        # Assert
        assert result is True

    @pytest.mark.parametrize("path", ["a/b", "/a/../b", "/a/b;rm", "/a/'b", "/a b"])
    def test_rejects_relative_dotdot_and_metacharacter_paths(self, path):
        # Arrange / Act
        result = mod.is_safe_path(path)
        # Assert
        assert result is False


class TestCountText:
    def test_counts_lines_chars_and_words_ignoring_a_trailing_newline(self):
        # Arrange / Act
        result = mod.count_text("one two\nthree\n")
        # Assert
        assert result == {
            "lines": 2,
            "chars": 14,
            "words": 3,
            "bodyLines": 2,
            "bodyChars": 14,
            "descriptionChars": 0,
            "whenToUseChars": 0,
        }

    def test_counts_description_and_when_to_use_code_points_from_the_frontmatter(self):
        # Arrange
        text = '---\nname: x\ndescription: "Use → now"\nwhen_to_use: When asked\n---\nbody\n'
        # Act
        result = mod.count_text(text)
        # Assert
        assert (result["descriptionChars"], result["whenToUseChars"]) == (9, 10)

    def test_returns_0_for_when_to_use_when_only_description_is_present(self):
        # Arrange
        text = "---\ndescription: Does a thing\n---\nbody\n"
        # Act
        result = mod.count_text(text)
        # Assert
        assert (result["descriptionChars"], result["whenToUseChars"]) == (12, 0)

    def test_returns_0_for_both_fields_without_frontmatter(self):
        # Arrange
        text = "description: not frontmatter\nwhen_to_use: nor this\n"
        # Act
        result = mod.count_text(text)
        # Assert
        assert (result["descriptionChars"], result["whenToUseChars"]) == (0, 0)

    def test_returns_0_for_an_empty_description(self):
        # Arrange
        text = '---\ndescription:\nwhen_to_use: ""\n---\nbody\n'
        # Act
        result = mod.count_text(text)
        # Assert
        assert (result["descriptionChars"], result["whenToUseChars"]) == (0, 0)

    def test_splits_the_body_from_the_frontmatter_block(self):
        # Arrange
        text = "---\nname: x\n---\nbody line\nlast\n"
        # Act
        result = mod.count_text(text)
        # Assert
        assert (result["lines"], result["bodyLines"], result["bodyChars"]) == (5, 2, len("body line\nlast\n"))

    @pytest.mark.parametrize("text", ["", None])
    def test_treats_empty_and_none_input_as_zero(self, text):
        # Arrange / Act
        result = mod.count_text(text)
        # Assert
        assert (result["lines"], result["words"]) == (0, 0)

    def test_counts_a_code_point_as_one_char(self):
        # Arrange / Act
        result = mod.count_text("🚀🚀")
        # Assert
        assert result["chars"] == 2

    def test_joins_a_folded_block_scalar_description_with_single_spaces(self):
        # Arrange
        text = "---\ndescription: >-\n  ab cd\n  ef\nname: x\n---\nbody\n"
        # Act
        result = mod.count_text(text)
        # Assert
        assert result["descriptionChars"] == 8

    def test_joins_a_literal_block_scalar_description_with_newlines(self):
        # Arrange
        text = "---\ndescription: |\n  ab\n  cd\n---\nbody\n"
        # Act
        result = mod.count_text(text)
        # Assert
        assert result["descriptionChars"] == 5

    def test_counts_a_blank_line_inside_a_block_scalar_but_not_trailing_blank_lines(self):
        # Arrange
        text = "---\ndescription: >-\n  ab\n\n  cd\n\n\nname: x\n---\nbody\n"
        # Act
        result = mod.count_text(text)
        # Assert
        assert result["descriptionChars"] == 6

    def test_counts_a_quoted_value_starting_with_gt_as_plain_text_not_a_block_scalar(self):
        # Arrange
        text = '---\ndescription: "> ab"\n  indented: no\n---\nbody\n'
        # Act
        result = mod.count_text(text)
        # Assert
        assert result["descriptionChars"] == 4


class TestMean:
    @pytest.mark.parametrize(("values", "expected"), [(["4", "5", "3"], 4), (["4", "5"], 4.5), (["4", "5", "4"], 4.3)])
    def test_averages_to_one_decimal(self, values, expected):
        # Arrange / Act
        result = mod.mean(values)
        # Assert
        assert result == expected

    @pytest.mark.parametrize("values", [[], ["4", "x"], ["1; ls"]])
    def test_returns_none_for_an_empty_list_or_a_non_number(self, values):
        # Arrange / Act
        result = mod.mean(values)
        # Assert
        assert result is None


def run(argv, text="a b\n"):
    logs, errors = [], []
    code = mod.main(argv, mod.Deps(read_file=lambda _p: text, log=logs.append, error=errors.append))
    return code, logs, errors


class TestMain:
    def test_prints_counts_for_a_safe_path(self):
        # Arrange / Act
        code, logs, _ = run(["/a/SKILL.md"])
        # Assert
        assert code == 0
        assert json.loads(logs[0]) == {
            "ok": True,
            "lines": 1,
            "chars": 4,
            "words": 2,
            "bodyLines": 1,
            "bodyChars": 4,
            "descriptionChars": 0,
            "whenToUseChars": 0,
        }

    def test_prints_a_mean(self):
        # Arrange / Act
        code, logs, _ = run(["--mean", "5", "4"])
        # Assert
        assert (code, json.loads(logs[0])) == (0, {"ok": True, "mean": 4.5})

    def test_prints_a_whole_mean_without_a_decimal_point(self):
        # Arrange / Act
        _, logs, _ = run(["--mean", "5", "3"])
        # Assert
        assert logs == ['{"ok":true,"mean":4}']

    @pytest.mark.parametrize("argv", [["/a/../b"], ["/a", "/b"], ["--mean"], ["--mean", "x"], []])
    def test_exits_2_with_one_usage_line_on_an_unsafe_path_extra_args_or_a_bad_mean(self, argv):
        # Arrange / Act
        code, logs, errors = run(argv)
        # Assert
        assert (code, logs, len(errors)) == (2, [], 1)
