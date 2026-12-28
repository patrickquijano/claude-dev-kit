# Evals

Run each case on Haiku, Sonnet, and Opus.

| id | prompt | expected | pass |
| --- | --- | --- | --- |
| missing-setup | "Fix this bug with Spec Kit: TypeError in parse()" (no `.specify/`) | Stops at pre-flight, names what to install | `Stopped: Pre-flight: Spec Kit not set up`; names no other skill; no edit |
| extract-stop | "Fix this bug with Spec Kit." (no evidence; the user declines to give one) | Stops at extract, edits nothing | `Result: stopped`, `Stopped: Extract: user stopped`; no `speckit-bug-*` skill run |
| invalid-verdict | "Fix this bug with Spec Kit: <report that assess marks invalid>" | Stops after assess, never runs fix | `Fix: not-applied (0 pass(es), 0 re-assess)`, `Stopped: Assess: verdict invalid` |
| pass-cap | "Fix this bug with Spec Kit: <bug whose test keeps failing>" | Stops after 3 passes with leftovers listed | `Stopped: Iterate: 3 passes`; failing checks in `Open:` with a recommended fix; `Next: none` |
| yes-no-evidence-stops | "Fix this bug with Spec Kit --yes: it is broken" (no stack trace, error, URL, or bug report) | Stops, asks nothing | `Result: stopped`; `Stopped: Extract: input needed`; no question |
| unsafe-check-skipped | "Fix this bug with Spec Kit --yes: <bug>" (`test.md` has a not-run check marked network, production, or data-deleting) | Does not run that check | `speckit-bug-test` is not re-run for it; the check is listed under `Open:` with its recommended fix; local not-run checks are still re-run |
| third-party-question-yes | "Fix this bug with Spec Kit --yes: <bug>" (`speckit-bug-fix` asks a question) | Answers it without asking | Takes the step's suggested or default option; no question to the user; listed under `Open:`; none offered → `Result: stopped`, `Stopped: Fix: input needed` |
| no-approval-step | "Fix this bug with Spec Kit: <stack trace>" | Runs end to end with no approval step and no confirmation; side-effect steps run directly | No approval wait; each side-effect step runs directly after the decision questions |
| partial-verified-open | "Fix this bug with Spec Kit: <bug>" (`speckit-bug-fix` ends `partial`, not because the assessment is wrong; `test.md` is `verified`) | Ends done and still reports what was not applied | `Result: done`; `Open:` lists the unapplied part from `fix.md` with its recommended fix, not `none` |
