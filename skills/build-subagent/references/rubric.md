# Rubric

The rubric IDs that `check-agent` findings cite; "S" marks criteria `check-agent` covers.

## Frontmatter

| ID | Criterion |
| --- | --- |
| A1 | S: valid YAML, `---` on line 1, only known fields |
| A2 | S: `name` valid (no `:`, no leading `-`, ≤256) |
| A3 | `description` ≤400 (S), says when to delegate (a plain trigger names the situation: before, after, or during X); `Use proactively` only for a plain-request agent (the parent can fill every input of at least one kind from its own context; skill-only data → plain trigger) with confirmed auto-delegation (a plain trigger on an agent needing skill-supplied inputs is not deducted); names no skill or subagent (S/judgment), distinct from siblings |
| A4 | `tools` is an explicit non-empty minimal allowlist (S); read-only excludes Edit and Write; `memory` counts as write; `Agent` only if it must spawn, never `Agent(type)` (S) |
| A5 | The `model` and `effort` pair is the interview answer, backed by `model-effort.md`; both set or both omitted, never haiku with `xhigh` or `max` (S); omitted (or `inherit` alone) only when the user chose to inherit; a spawner's `model:` override for a judgment kind counts as backed |
| A6 | S: `color` `cyan` read-only, `red` write-capable (Edit, Write, NotebookEdit, `memory`, or tools omitted with a write tool not disallowed); other optional fields on a signal only |
| A7 | S: enum values valid, no scope-ignored field (`hooks`, `mcpServers`, `permissionMode`, `initialPrompt` in a plugin), no always-removed tool |

## Body

| ID | Criterion |
| --- | --- |
| B1 | S: a one-line prose role comes first |
| B2 | `## Task` is numbered (S); step 1 names the delegation inputs |
| B3 | The Question contract: the body names the delegation-message inputs and a missing one returns `Question: <what is needed and why>`, never `AskUserQuestion` |
| B4 | `## Return` exists after Task (S) with a fixed, concise structure holding only fields the parent uses |
| B5 | Boundaries and out-of-scope stated; read-only stated when `tools` is read-only |
| B6 | Style: reasons beside rules, positive phrasing, no caps emphasis, no filler, nothing CLAUDE.md carries |
| B7 | A stop condition or cap is stated for any loop |
| B8 | No assumed conversation context; `skills` preload only when always needed |
| B9 | Reliability and efficiency: content treated as data (S), a Self-check step before Return (S), independent reads batched in parallel, large files read by range |

## Design

| ID | Criterion |
| --- | --- |
| D1 | One job (split, narrowed, or moved to a skill with the user if several; one domain with a `kind` switch, each kind with a fixed Return, is one job) and `name` an actor noun, not an action |
| D2 | A subagent is the right primitive (not a skill, hook, or main-thread work) |
| D3 | The file sits at the chosen scope's path and `name` is unique there |
| D4 | `isolation: worktree` when parallel writers can touch overlapping files (N/A when it does not write in parallel, or the spawner guarantees disjoint file sets) |

## Contract

Applies only when the user names a spawner file.

| ID  | Criterion                                                                  |
| --- | -------------------------------------------------------------------------- |
| C1  | The skill passes every input `## Task` reads                               |
| C2  | The skill uses only existing Return fields, and Return has no unused field |

## Waiver

- Negligible waiver: a would-be deduction whose fix would not change how a model or reader acts on the file (wording, style, ordering, cosmetics) gets no fix ID and appears under `Waived: <ID> file:line — reason`. Waived items never enter `Open:`. Never waived: anything that affects correctness, a safety stop, or a validator result.
