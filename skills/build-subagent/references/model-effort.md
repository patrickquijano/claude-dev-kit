# Model and effort

The one source for a subagent's `model` and `effort`. The `cdk:build-subagent` and `cdk:audit-subagent` skills hold identical copies; change both together.

## Set or omit

- Set `model` and `effort` together when the subagent uses a different model from the main session, or when cost and quality must be the same on every invocation.
- Omit both only when the subagent should inherit the session defaults. `model: inherit` with no `effort` means the same and records the choice in the file.
- Never set one without the other: the session's effort level does not apply to a subagent on another model (<https://code.claude.com/docs/en/model-config#effort-level-of-subagents-and-teammates>). `model: inherit` with an `effort` counts as one without the other.

## Pairs

The rows run from the lowest to the highest cost and capability. One step up is the next number and one step down is the previous one, even when the model changes: one step down from opus / medium is opus / low.

| # | Pair | Use when |
| --- | --- | --- |
| 1 | haiku / low | Structured input, single value output, the caller reviews the result, a wrong answer is cheap |
| 2 | haiku / medium | Well-defined task, short coherent output, the result is reviewed before downstream use |
| 3 | haiku / high | Simple scope, correctness is load-bearing, output used without review, silent failure is the risk |
| 4 | sonnet / low | Clear scope, iterating fast, each result reviewed before the next step |
| 5 | sonnet / medium | Clear scope and acceptance criteria, some judgment needed, light review acceptable; the default for routine work |
| 6 | sonnet / high | Mistakes are hard to detect, edge cases likely, spans multiple files or an existing codebase |
| 7 | sonnet / xhigh | Multi-step reasoning needed, Opus cost not justified, output is load-bearing |
| 8 | opus / low | Needs Opus knowledge, not reasoning depth; single-turn question or classification, fully specified input |
| 9 | opus / medium | Complex multi-step work, defined scope, the model must plan before acting |
| 10 | opus / high | Costly mistakes, security, auth, or data-integrity domain, edge cases must be found, not assumed away |
| 11 | opus / xhigh | Open-ended hard problem, the model works independently, run unattended, high cost of a wrong answer |

## Rules

- Never set haiku / xhigh or haiku / max.
- Promote haiku to sonnet when the task spans files, requires cross-file reasoning, or has ambiguous requirements; then take the sonnet row that fits.
- Promote sonnet / high to opus / high when the subagent's main domain is security, compliance, or financial logic. A subagent with security as one of several areas is judged on its hardest step.
- Several rows fit → recommend the row for the hardest step and name the other row. No row clearly fits → sonnet / medium.
- A full model ID counts as its family.
- `fable` and `max` are outside the table: never recommend them. They stand only when the user, the subagent file, or the project's rules say why opus / xhigh is not enough.
- A sibling subagent's pair is context, never a reason to leave the table.

## Choose

1. Read the job, inputs, tools, return shape, and who checks the result: the caller, the user, a command, or no one. A stock line that the parent acts on the return unverified does not mean that no one checks it.
2. Match them to the pairs, then apply the rules, promotions last. The result is the recommended pair.
3. Name the facts that decided it, each with its source (`file:line` or the user's words). Never decide from the name alone.

## Ask

One single-select question with AskUserQuestion and these options, in this order. Each description gives the row's use case and the trade-off against the recommended pair.

1. The recommended pair, marked `(Recommended)`, with the deciding facts.
2. One step up in cost and capability.
3. One step down in cost and capability. When a promotion rule excludes that pair, its description says so.
4. Inherit session defaults: omit both fields. The description says that a later audit asks again unless the file sets `model: inherit`.

- haiku / low has no step down and opus / xhigh has no step up: leave that option out.
- The four options fill the question, so `Stop`, another pair, or keeping the current pair comes through Other. A half pair or a haiku pair the rules forbid is asked again once, with the reason.
- Print no score table: the pairs table is the criterion.
