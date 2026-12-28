# Commands

| Name | Command | Purpose |
| --- | --- | --- |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) |
| `repo-root` | `git rev-parse --show-toplevel` | Repo root; fail falls back to cwd (preloaded in Context) |
| `docker-check` | `command -v docker` | Whether docker is installed |
| `real-path` | `realpath '<Dockerfile or its directory>'` | Resolve symlinks before the target bound check |
| `link-check` | `ls -ld '<path>'` | Tell a dangling symlink (listed) from a missing path |
| `build-check` | `docker build --check -f <Dockerfile> <context>` | Build checks only, no image (run by the reviewer, or inline when it is unavailable) |
| `hadolint-probe` | `command -v hadolint` | Whether hadolint is installed; no output → `not installed` |
| `hadolint-lint` | `hadolint <Dockerfile>` plus the `--ignore` flags in practices.md `## Packages` | Lint, when installed (run by the reviewer, or inline when it is unavailable) |
| `resolve-tag` | `python3 ${CLAUDE_SKILL_DIR}/scripts/resolve_tag.py --image <repo or namespace/repo> [--runtime <major.minor>] --variant <suffix or ubuntu>` | Highest stable exact tag from Docker Hub as JSON (`ok`, `tag`, optional `truncated`) |
| `image-build` | `docker build -f <Dockerfile> -t cdk-build-test:<run id> <context>` | Test build to a throwaway tag (default target only) |
| `image-inspect` | `docker image inspect cdk-build-test:<run id> --format '{{.Config.User}} {{json .Config.ExposedPorts}}'` | User and ports of the test image, compared with the chosen values |
| `image-remove` | `docker image rm cdk-build-test:<run id>` | Remove the throwaway test image |
| `tool-probe` | `docker run --rm --entrypoint sh <image> -c 'command -v <tool>'` | Path of a tool inside a trusted image, for `COPY --from` (not in `allowed-tools`, so the permission prompt approves it; ask no question) |
