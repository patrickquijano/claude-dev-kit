# Commands

| Name | Command | Purpose |
| --- | --- | --- |
| `repo-root` | `git rev-parse --show-toplevel` | Repo root; fail falls back to cwd (preloaded in Context) |
| `docker-check` | `command -v docker` | Whether docker is installed |
| `node-check` | `node --version` | Node version; run before `dclint`, compare with the `dclint-engines` minimum |
| `compose-validate` | `docker compose -f <file> [-f <override>]... config --quiet` | Validate the file (with `<file>` as `compose.yaml` first when scoped and `compose.yaml` exists, else alone); exit 0 ok; never print or log its output (asks for approval: `config` can expose secrets) |
| `compose-validate-raw` | `docker compose -f <file> [-f <override>]... config --quiet --no-interpolate` | Validate the structure when `${VAR:?err}` blocks interpolation (asks for approval) |
| `dclint-version` | `npm view dclint version` | Latest stable `dclint`, pinned in the rows below |
| `dclint-engines` | `npm view dclint@<version> engines --json` | Node minimum the pinned `dclint` release states |
| `compose-rename` | `git mv docker-compose.yml compose.yaml` (or `docker-compose.yaml`, or `compose.yml`, which the permission prompt approves) from the compose root; in a named directory `git mv <dir>/<old file> <dir>/compose.yaml` (the permission prompt approves it) | Rename an existing `compose.yml` or `docker-compose.y*ml` to `compose.yaml` in its own directory when the user chose it; the only file move |
| `dclint` | `npx --yes dclint@<version> [--disable-rule <rule>]... <file>` | Lint the file; errors exit nonzero, warnings fail only past `--max-warnings` (asks for approval) |
