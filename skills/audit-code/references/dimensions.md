# Dimensions

Each dimension maps to one reviewer kind. The brief passes every selected dimension's checklist below, native or extra, to its kind; a dimension whose checklist the kind lacks joins that kind's brief as an extra checklist. The reviewer reports only findings of the selected dimensions, and starts each finding's `problem:` with the dimension name in parentheses.

## Contents

- Mapping · Red flags · Potential issues · Performance · Misconfiguration · Enhancements · Improvements · Security · Reliability and error handling · Concurrency · Test coverage · Maintainability and duplication · Dependencies and supply chain · Observability · Docs and config drift

## Mapping

| Dimension                       | Kind          | Native to the kind  |
| ------------------------------- | ------------- | ------------------- |
| Red flags                       | `correctness` | yes                 |
| Potential issues                | `correctness` | yes                 |
| Performance                     | `quality`     | yes                 |
| Misconfiguration                | `quality`     | no, extra checklist |
| Enhancements                    | `quality`     | no, extra checklist |
| Improvements                    | `quality`     | yes                 |
| Security                        | `security`    | yes                 |
| Reliability and error handling  | `correctness` | yes                 |
| Concurrency                     | `correctness` | yes                 |
| Test coverage                   | `quality`     | yes                 |
| Maintainability and duplication | `quality`     | yes                 |
| Dependencies and supply chain   | `security`    | yes                 |
| Observability                   | `quality`     | no, extra checklist |
| Docs and config drift           | `quality`     | no, extra checklist |

Overlaps have one owner: hard-coded credentials or secrets → Security; a skipped test → Test coverage; insecure defaults → Security; a swallowed catch (Reliability) or an error path that logs nothing (Observability) → Reliability; dead branches or copy-paste (Red flags) or dead code or duplication (Maintainability) → Maintainability; disabled checks (Red flags) or a skipped test (Test coverage) → Test coverage. When the owner is not selected, use the selected dimension's name. Every bullet stays so a narrowed focus still covers it; the owner decides the `problem:` prefix.

A run spawns a kind only when at least one selected dimension maps to it.

## Red flags

- Code that cannot work as written: dead branches, inverted conditions, unreachable returns.
- Hard-coded credentials, hosts, or paths; TODO or FIXME markers on a live path.
- Disabled checks: a skipped test, a suppressed warning, a bypassed validation.
- Copy-paste with one site left unchanged.

## Potential issues

- Null or empty input, boundaries, off-by-one, and unhandled return values.
- Time, timezone, encoding, and number precision handling.
- State left behind after a failure; resources not released.
- A changed signature whose callers were not updated.

## Performance

- Work inside a loop that could run once: repeated I/O, queries, or parsing.
- N+1 access; a full scan where a lookup serves.
- Unbounded growth: a cache, queue, or list with no limit.
- Blocking calls on a hot or async path; missing pagination or streaming.
- Report only what the code shows; no guess about measured speed.

## Misconfiguration

Extra checklist for `quality`.

- Insecure or debug defaults left on: open permissions, verbose errors, disabled verification.
- A setting that contradicts another file (ports, versions, paths, environment names).
- A build, CI, container, or deploy file with an unpinned image, a floating tag, or an unused variable.
- A required setting with no default and no check at startup.

## Enhancements

Extra checklist for `quality`.

- A missing capability the surrounding code clearly implies (an unhandled case of an enum, a flag documented but not wired).
- A user-facing message or error that gives no next step.
- Report only an enhancement with a concrete, small fix; otherwise a `question`.

## Improvements

- A simpler form exists: a loop that is a built-in, a branch that is a lookup.
- Naming or structure that hides intent; an abstraction with one caller.
- Comments that say what, not why, or no longer match the code.
- Inconsistency with the surrounding code or the project rules.

## Security

- Injection (shell, SQL, path, template) and unvalidated untrusted input.
- Missing authentication or authorization checks; trust of a client-side value.
- Secrets in code, config, or logs; crypto misuse.
- Server-side request forgery; unsafe deserialization; insecure defaults.

## Reliability and error handling

- A swallowed or generic catch; an error with no context.
- A retry with no limit, backoff, or idempotency.
- A timeout missing on a network or process call.
- Partial failure that leaves data inconsistent; cleanup skipped on an error path.

## Concurrency

- Shared mutable state without a guard; check-then-act races.
- Lock ordering and held locks across a slow call.
- Missing await or a fire-and-forget task whose failure is lost.
- Non-atomic file or database updates that two runs can interleave.

## Test coverage

- A changed behavior with no test, a failure path included.
- A test that asserts nothing, or only that a call happened.
- A skipped, weakened, or flaky-by-design test.
- Fixtures that hide the case the code handles.

## Maintainability and duplication

- The same logic in three or more places.
- A function or file doing several jobs; deep nesting; a long parameter list.
- A public interface changed without its callers or docs.
- Dead code that no caller reaches.

## Dependencies and supply chain

- A new or unpinned dependency; a dependency used for one helper.
- A lockfile out of step with its manifest.
- A workflow or script that runs untrusted input or an unpinned action.
- A dependency with a known-bad pattern (an install script, a wildcard version).

## Observability

Extra checklist for `quality`.

- An error path that logs nothing, or logs a secret or personal data.
- A log line with no context (id, operation) to trace a failure.
- A failure reported as success; a health check that checks nothing.
- No metric or signal for a new background job or queue.

## Docs and config drift

Extra checklist for `quality`.

- A README, comment, or help text that no longer matches the code.
- An example, sample config, or schema missing a new option.
- A documented default that differs from the coded default.
- A renamed item still named the old way in docs or config.
