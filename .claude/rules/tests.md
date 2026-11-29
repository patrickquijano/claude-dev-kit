---
paths:
  - '**/*.mjs'
  - tests/**
---

# Tests

- A runtime ES module (`hooks/`, `.claude/hooks/`, `.husky/`, `skills/*/scripts/`, `skills/*/assets/`; not config such as `eslint.config.mjs`) has a unit test under `tests/unit/` at the mirrored path, with ≥2 positive and ≥2 negative cases per exported function.
- Unit tests do I/O only through stubbed `deps` per `.claude/rules/es-modules.md` and never touch real fs, git, network, or processes: `grep -rn "node:child_process\|mkdtemp" tests/unit` stays empty (stub keys named `spawn` are fine).
- Behavior that needs real I/O (temp git repos, spawned CLIs, stdin→stdout contracts) goes in `tests/integration/` at the mirrored path. Same `// Arrange`, `// Act`, `// Assert` comments, one Act per test, temp dirs removed in `after`, no network.
- No integration tests in `tests/unit/`; move existing ones with `git mv` so history follows.
- Test pairs for intentionally mirrored modules (byte-identical except for the import path or line 1) are expected duplicates; each mirror is named where its sync rule lives (Husky: `.claude/rules/git-hooks.md`; `count.mjs`: `skills/audit-skill/scripts/count.mjs` and `skills/audit-subagent/scripts/count.mjs`, identical after line 1; GitHub Projects: the five `skills/*github-project*/references/conventions.md` copies, byte-identical, pinned by `tests/integration/skills/github-project-conventions-parity.test.mjs`).
- Changing user-facing skill or agent wording: grep `tests/` for the old phrase and update pinned assertions in the same commit.
- Verify: `npm test` (single-suite commands: `.claude/CLAUDE.md` Commands).
