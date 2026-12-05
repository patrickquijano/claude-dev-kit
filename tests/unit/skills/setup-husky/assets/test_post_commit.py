from support import load_script

mod = load_script("skills/setup-husky/assets/post_commit.py")


def make_deps(results):
    """Build stub deps; `results` maps a git subcommand ("log" or "verify-commit") to its Run."""
    logged, calls = [], []

    def run(args):
        calls.append(["git", *args])
        return results[args[0]]

    return mod.Deps(run=run, log=logged.append), logged, calls


class TestMain:
    def test_prints_a_passing_line_with_the_subject_when_head_is_signed(self):
        # Arrange
        deps, logged, _calls = make_deps({"log": mod.Run(0, "feat: add x\n"), "verify-commit": mod.Run(0)})
        # Act
        mod.main([], deps)
        # Assert
        assert logged == ['✅ Signed: "feat: add x"']

    def test_returns_0_and_calls_git_with_fixed_arguments(self):
        # Arrange
        deps, _logged, calls = make_deps({"log": mod.Run(0, "s"), "verify-commit": mod.Run(0)})
        # Act
        code = mod.main([], deps)
        # Assert
        assert code == 0
        assert calls == [["git", "log", "-1", "--format=%s"], ["git", "verify-commit", "HEAD"]]

    def test_prints_a_failing_line_with_the_indented_git_error_when_verification_fails(self):
        # Arrange
        deps, logged, _calls = make_deps(
            {"log": mod.Run(0, "fix: y\n"), "verify-commit": mod.Run(1, "", "bad signature\nline two")}
        )
        # Act
        mod.main([], deps)
        # Assert
        assert logged == ['❌ Signed: "fix: y"', "   bad signature\n   line two"]

    def test_falls_back_to_a_default_reason_when_git_gives_no_error_text(self):
        # Arrange
        deps, logged, _calls = make_deps({"log": mod.Run(0, "x\n"), "verify-commit": mod.Run(1, "", "")})
        # Act
        mod.main([], deps)
        # Assert
        assert logged[1] == "   commit has no signature"

    def test_still_returns_0_when_git_cannot_be_spawned(self):
        # Arrange
        deps, logged, _calls = make_deps(
            {"log": mod.Run(None), "verify-commit": mod.Run(None, error="spawn git ENOENT")}
        )
        # Act
        code = mod.main([], deps)
        # Assert
        assert code == 0
        assert logged == ['❌ Signed: ""', "   spawn git ENOENT"]
