---
paths:
  - '**/*.py'
  - tests/**
---

# Tests

- pytest config is in `pyproject.toml` (importlib mode, `tests/` on `pythonpath`, strict markers and config); the import mode follows the [pytest good practices](https://docs.pytest.org/en/stable/explanation/goodpractices.html).
- A runtime Python file (`.claude/hooks/`, `.husky/`, `skills/*/scripts/`, `skills/*/assets/`) has a pytest unit test `test_<file>.py` under `tests/unit/` at the mirrored path, with ≥2 positive and ≥2 negative cases per public function. Load the script with `from support import load_script` (`mod = load_script("skills/<name>/scripts/<file>.py")`).
- Tests that only read Markdown, frontmatter, or workflow text are pytest policy tests under `tests/integration/`.
- Unit tests do I/O only through stubbed `deps` per `.claude/rules/python.md` and never touch real fs, git, network, or processes: `grep -rn "subprocess\|tempfile\|mkdtemp" tests/unit` stays empty (stub keys named `spawn` are fine).
- Behavior that needs real I/O (temp git repos, spawned CLIs, stdin→stdout contracts) goes in `tests/integration/` at the mirrored path. Same `# Arrange`, `# Act`, `# Assert` comments, one Act per test, `pytest.mark.parametrize` for table cases, `tmp_path` for temp dirs, no network.
- No integration tests in `tests/unit/`; move existing ones with `git mv` so history follows.
- Test pairs for intentionally mirrored modules (byte-identical except for the import path or line 1) are expected duplicates; each mirror is named where its sync rule lives (Husky: `.claude/rules/git-hooks.md`; `count.py`: `skills/audit-skill/scripts/count.py` and `skills/audit-subagent/scripts/count.py`, identical after the docstring's first line; `open_items.py`: `skills/record-open-items/scripts/open_items.py` and `skills/address-open-items/scripts/open_items.py`, byte-identical, pinned by `tests/integration/skills/test_open_items_parity.py`; `file_types.py`: `skills/setup-linters/scripts/file_types.py` and `skills/setup-formatters/scripts/file_types.py`, byte-identical, pinned by `tests/integration/skills/setup-formatters/scripts/test_file_types_cli.py`; `ignore_paths.py`: the same two directories, byte-identical, pinned by `tests/integration/skills/setup-formatters/scripts/test_ignore_paths_cli.py`; `plan.py`: the same two directories, byte-identical, pinned by `tests/integration/skills/setup-formatters/scripts/test_plan_cli.py`; `strip_attribution.py`: `skills/open-github-pull-request/scripts/strip_attribution.py` and `skills/open-gitlab-merge-request/scripts/strip_attribution.py`, byte-identical, pinned by `tests/integration/skills/test_attribution_policy.py`; GitHub Projects: the `skills/*github-project*/references/conventions.md` copies, byte-identical, pinned by `tests/integration/skills/test_github_project_conventions_parity.py`).
- Changing user-facing skill or agent wording: grep `tests/` for the old phrase and update pinned assertions in the same commit.
- Verify: `pnpm test` (runs `pytest`; single-file commands: `.claude/CLAUDE.md` Commands).
