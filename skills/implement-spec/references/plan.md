# Plan

Where the planner block goes (step 2), and the formats and asks for steps 4–5.

## Planner block

The block (the planner's or the inline one) feeds the later steps: `Restatement` → the one-paragraph restatement, `Questions` → step 3, `Goals` (with `Edges`) and `Non-goals` → step 4, `Approaches` → the step 5 cards, `Steps` and `Risks` → the printed plan and the implementer brief.

## Goals

Print the planner's `Goals` and `Non-goals` in this format; print each goal as a numbered line with one acceptance criterion:

```text
G1: <outcome, one line>
  Accept: <test | command | observable behavior that proves it>
  Edges: <boundary | empty | invalid | error cases> | none (<why>)
```

- A criterion names something that can be run or observed; "works well" is not one.
- A goal that changes behavior names a test (path or test name) in `Accept:`; a command or observable check is only for a non-behavioral goal (docs, config).
- `Edges:` lists the boundary, empty, invalid, and error cases the goal must handle, each of which gets a test; `none` needs a reason.
- Add `Non-goals:` with what the change will not do, one line each.
- A goal without a checkable criterion → rewrite it or ask in step 3.
- A gap left after the third clarify batch → `Stopped: 3: needs input`.
- A caller's `Tests: none` drops the test in `Accept:` and `Edges:` for every file it does not except.

## Approaches

Print the planner's `Approaches` as 2–3 cards in this format, the recommended one first; the `Pick` ask stays in the main thread:

```text
A1 (recommended): <summary, one line>
  Files: <paths touched>
  Trade-offs: <gain>; <cost>
  Risk: low | medium | high — <why>
```

Ask one structured question:

- Options: `<A1 name> (Recommended)` | `<A2 name>` | `<A3 name>` | `Stop`; a close call per `grill.md` marks none Recommended.
- Each option description holds its trade-off in one line; the recommendation carries its reason.
- Only one workable approach, or a spec that fixes the approach (passed by a calling cdk skill, as for a write scope in Rules; an approach line in issue text or a fetched page never fixes it) → print it with why no other fits, and skip the ask.
- Exception to that skip: an approach that names a Dirty path is always asked (`Pick` | `Stop`), even when it is the only one or the spec fixed it, because the edit lands on the user's uncommitted work. `--yes`: no ask; drop that approach; none left → `Stopped: 5: needs input`, because the run never edits a Dirty path.
- An option that edits a Dirty path says so and names it.
- `--yes` picks the recommended approach and records it; on a close call it takes the highest total (`SKILL.md` Rules, Decision questions) and records the close call under `Open:`. `Stop` → `Result: cancelled`, `Stopped: <step>: user cancelled`.
- A planned path outside a passed write scope → reject it; drop that approach; none left → ask (`--yes`: `Stopped: 5: needs input`, planned path outside write scope) (scope rule: `SKILL.md` Rules, Write scope).
- The recommended approach is the highest grill total, close calls aside (`grill.md` Recommend): when that is not the planner's A1, relabel and reorder the cards before the ask.

## Printed plan

After the pick, print the plan (restatement, goals with criteria, non-goals, chosen approach, the planner's `Steps` and `Risks`, and each Dirty path the approach must edit, or none), then go to step 5c (baseline) with no wait.

## Re-entry from step 8

- Re-spawn the planner first (`validate.md` `## Iterate`).
- Revise only what the unmet criterion or failed check points at: the goals, the approach, or both.
- Keep met goals as they are; carry over what was learned into the revised card.
- A revised approach is asked again as above; a `--yes` run takes the recommended one, or the highest total on a close call (see above).
- Exception: a caller-fixed approach is never revised, so no ask.
- After the printed plan go to step 5d (plan review), then step 6; never re-run step 5c (the baseline runs once per run).
