# Grill

Read whenever the scope question (step 1b) or its `--yes` default is reached, and print the score table either way, including under `--yes`. The interactivity check comes first: headless without `--yes` → `Stopped: 1: cannot interact` before any score table is printed.

## Table

Print before the question; options in alphabetical order. Scores come from repo facts (file counts, branch state), each cited or marked "unverified".

| Option          | Risk coverage (45) | Cost to run (30) | Fit to the stated goal (25) | Total |
| --------------- | ------------------ | ---------------- | --------------------------- | ----- |
| Entire codebase | 5 unverified       | 1 unverified     | 3 unverified                | 66    |
| Git diff        | 2 unverified       | 5 unverified     | 3 unverified                | 63    |
| Recent changes  | 4 unverified       | 4 unverified     | 4 unverified                | 80    |

## Weights

- The criteria and integer weights above are fixed defaults (sum 100), printed before any option is scored; the user's stated goals replace them only when the user names others.
- Anchors: risk coverage 1 = a sliver of the code, 3 = the changed code, 5 = every file; cost to run 1 = every file reviewed, 3 = tens of files, 5 = a few files; fit 1 = ignores the request, 3 = partly matches, 5 = matches the request.
- Entire codebase over 60 tracked files: flag the row "over the 60-file cap" and score Cost to run 1.

## Total

`Total = sum(weight × score) / 5`, range 20-100.

## Recommend

- Mark the top option as Recommended only when it leads the runner-up by more than 5 points; else mark none and say "close call".
- Under `--yes` take the Recommended option; with none, take `Recent changes` and list "close call" under `Open:`.
- A lead that rests on unverified scores is said so.

## Sensitivity

Move 10 weight points between each ordered pair of criteria (floor 0) and recompute; if the winner changes, name the shift and the new winner. With the default scores `Recent changes` stays the winner under every shift.

## Options

Each description states, in similar length, the total, the main advantage, and the main weakness. The Recommended option also states the strongest case against it: it can miss a flaw in code that did not change recently.
