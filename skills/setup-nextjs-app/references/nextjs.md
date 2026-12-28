# Next.js

## Contents

- Scaffold · Structure · Tailwind · Vitest · Playwright · Orval · Samples

## Scaffold

- `create-app` into `<scratch>/app` with `--disable-git` and the picked package manager, linter, and `src/` choices; then `collisions`, listing each colliding path under `Open:` with the change it would take, and only then `move-files`, which never overwrites; print the moved-file list after it. A user file kept by `move-files` is never edited by a later step.
- After `move-files`, set `name` in the root `package.json` to the target folder's npm-safe name (lowercase, each character outside `[a-z0-9._-]` as `-`, no leading `.`, `_`, or `-`), because `create-app` names it `app`.
- A collision on an existing framework manifest (`package.json` of a non-Next.js app) stops the run after `collisions` and before `move-files`, with `Result: stopped` and `Stopped: 6: <manifest> collision`, because nothing after it can succeed. An existing `next` dependency is configure-only and unaffected. Any existing `package.json` with no `next` dependency is such a collision, a tooling-only one included (only husky, commitlint, or prettier `devDependencies` and no app); the report says under `Open:` that the `package.json` has no `next` dependency (tooling-only included) and to move it or run in an empty folder.
- Accept: `package.json` has the resolved Next.js version; no `.git` was created in the scratch output.

## Structure

- Folders per the official project-structure docs for the picked `src/` choice.
- Accept: `app/` (or `src/app/`) exists with a layout and page.

## Tailwind

- Per research for the resolved Tailwind major; no `tailwind.config.js` unless research requires it (N4).
- Accept: a utility class renders in the production build.

## Vitest

- `test.projects`: `unit` (`tests/unit/**`, mirroring `src` paths) and `integration` (`tests/integration/**`).
- `@vitest/coverage-v8` with `coverage.include` the source dir; thresholds 80 for lines, functions, branches, and statements; exclude Orval-generated dirs and async Server Components with the cited reason.
- Accept: `unit` passes and enforces the thresholds.

## Playwright

- `testDir: tests/e2e`; `webServer` runs a production build and start.
- Playwright installs browsers separately: run `e2e-browsers` after the package is added and before `e2e`.
- Accept: `e2e` passes against the build.

## Orval

- Orval input is the OpenAPI spec path from step 4. Under `--yes` with no spec in the repo, write a minimal placeholder `openapi.yaml` (the OpenAPI version the Orval docs accept, `info`, and one `GET /health` path with a 200 response) and list it under `Open:` as a placeholder the user replaces; never overwrite an existing file at that path.
- `orval.config.ts` with the picked client mode, `zod` output, and MSW mocks; Faker supplies mock data.
- Generated paths excluded from coverage and lint (N6).
- Accept: `orval` runs against the given or placeholder spec and the output compiles.

## Samples

- Add sample tests only as needed for the thresholds: a unit test, an integration test using MSW (handlers generated from the same spec), and one E2E test.
- Accept: `lint`, `typecheck`, `unit`, and `e2e` all pass.
