# Commands

| Name | Command | Purpose |
| --- | --- | --- |
| `repo-root` | `git rev-parse --show-toplevel` | Repo root; fail falls back to cwd (preloaded in Context) |
| `docker-check` | `command -v docker` | Whether docker is installed |
| `node-check` | `node --version` | Node version; run before `dclint`, compare with the `dclint-engines` minimum |
| `swarm-state` | `docker info --format '{{.Swarm.LocalNodeState}}'` | Swarm state: `active` or `inactive`; reported only, never a gate |
| `stack-validate` | `docker stack config -c <file> [-c <override>]... > /dev/null` | Validate the stack file alone (a further `-c` file only when the user names it for deploy), output discarded; exit 0 ok (asks for approval: the output can expose secrets) |
| `stack-validate-raw` | `docker stack config --skip-interpolation -c <file> [-c <override>]... > /dev/null` | Validate the structure of the stack file alone (a further `-c` file only when the user names it for deploy) when `${VAR:?err}` blocks interpolation, output discarded (asks for approval) |
| `dclint-version` | `npm view dclint version` | Latest stable `dclint`, pinned in the row below |
| `dclint-engines` | `npm view dclint@<version> engines --json` | Node minimum the pinned `dclint` release states |
| `dclint` | `npx --yes dclint@<version> [--disable-rule <rule>]... <file>` | Lint the file; errors exit nonzero, warnings fail only past `--max-warnings`; adds the rules in `practices.md` `## Swarm lint triage` (asks for approval) |
