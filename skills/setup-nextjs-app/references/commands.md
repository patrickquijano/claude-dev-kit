# Commands

Run by name; never alter flags. Versions come from the resolver; a pinned number never appears in this skill. `<pm>` and `<exec>` follow the chosen package manager; `<version>` is the resolved version of that package.

| Name | Command | Purpose |
| --- | --- | --- |
| `git-root` | `git rev-parse --show-toplevel` | Fails outside a git repo (preloaded) |
| `node-version` | `node --version` | Fails when Node.js is missing (preloaded) |
| `next-engines` | `npm view next engines` | Minimum Node for Next.js |
| `latest` | `npm view <pkg> dist-tags.latest` | Latest stable version; fallback registry row |
| `pm-check` | `command -v <pm>` | Fails when the package manager is missing |
| `scratch` | `mktemp -d` | Scratch dir for the scaffold |
| `create-app` | `<exec> create-next-app@<version> <scratch>/app --disable-git` | Scaffold into `<scratch>/app`, because the dir name becomes the npm name and npm rejects the capitals in `mktemp -d` names; flags per research |
| `collisions` | `diff -rq -x .git -x node_modules "<scratch>/app" "<root>"` | Run after the scaffold and before `move-files`; each `Files ... differ` or type-mismatch line is a collision; exit 1 = differences found, not a failure, so read the output |
| `move-files` | `cp -Rn "<scratch>/app/." "<root>"` | Copy the scaffold from `<scratch>/app` into the repo root without overwriting; collisions come from the `collisions` row run first (a colliding file is never overwritten; it is listed under `Open:` with the change it would take), and `cp -n` itself lists none; a non-zero exit (GNU `cp` 9.2+ exits 1 when it skips a file) only means skipped collisions already listed, so judge success from the `collisions` list; then set the `package.json` `name` (`nextjs.md` `## Scaffold`) |
| `add` | `<pm> add <pkg>@<version>` | Dependencies; `-D` for dev tools (`npm install -D`) |
| `lint` | `<pm> run lint` | ESLint CLI or Biome per the pick |
| `typecheck` | `<exec> tsc --noEmit` | Type check |
| `unit` | `<exec> vitest run --coverage` | Unit and integration projects with coverage thresholds |
| `e2e-browsers` | `<exec> playwright install` | Install the Playwright browsers before `e2e` |
| `e2e` | `<exec> playwright test` | End-to-end tests against a production build |
| `orval` | `<exec> orval` | Generate the client, Zod schemas, and MSW mocks |
