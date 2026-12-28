# Practices

Sources are Docker docs unless noted. **Required** = always applied; **Recommended** = applied only when the input or a user answer asks for it, else skipped with a reason. `dclint` rule names are from <https://github.com/zavoloklom/docker-compose-linter/blob/main/docs/rules.md>.

## Contents

- File names · Long syntax · Defaults · Image tags · Plain Compose · Gaps

## File names

- **Required** base file `compose.yaml`; a scoped or environment file `compose.<scope-or-environment>.yaml` (`compose.prod.yaml`), the name asked. Never create `docker-compose.yml`, `docker-compose.yaml`, or any `.yml` file. `compose.yaml` is the preferred name and wins if both exist (<https://docs.docker.com/compose/intro/compose-application-model/>).

## Long syntax

- **Required** every service entry below is a mapping, never the short string or list form; a short entry in an existing file is converted with the same meaning (<https://docs.docker.com/reference/compose-file/services/>):
  - `ports`: `target`, plus `published` when published, `host_ip` when bound to an interface.
  - `volumes`: `type`, `source`, `target`; `read_only` only when `true`.
  - `secrets` and `configs`: `source`; `target`, `uid`, `gid`, `mode` only when set.
  - `depends_on`: per service a `condition`, which the long form requires; `required` and `restart` only when non-default.
  - `env_file`: list items of `path`; `required` only when `false`.
  - `networks`: a mapping per network, `{}` when it has no attributes; `aliases` and similar only when asked.
  - `build`: a mapping with `context`; `dockerfile` and `args` only when stated.
- **Required** top-level `volumes`, `networks`, `secrets`, and `configs` entries carry only non-default attributes; an entry with none is written `<name>: {}`.

## Defaults

- **Required** never write a key whose value equals its documented default; a key the syntax requires (`type`, `target`, `condition`) stays (<https://docs.docker.com/reference/compose-file/services/>, <https://docs.docker.com/reference/compose-file/networks/>).
- **Required** confirmed defaults, omitted when equal: `restart: no`; port `protocol: tcp`; `read_only: false`; `depends_on` `required: true`, `restart: false`; `env_file` `required: true`; `internal: false`; `attachable: false`; `external: false`; `healthcheck` `interval: 30s`, `timeout: 30s`, `retries: 3`, `start_period: 0s`; secret `target: /run/secrets/<source>`.
- **Required** Compose files carry no `deploy` placement or update keys; a file that needs them stops the run (the key list is in `flow.md` `## Pre-flight`).
- **Required** a default not listed here and not confirmed on the reference pages → keep the key as stated and list it under `Open:`; never judge it from memory.

## Image tags

- **Required** every `image:` pinned to the most specific tag: `<X.Y.Z>` or `<X.Y.Z>-<variant>`; never `latest`, `stable`, a major tag, a `major.minor` tag unless the image publishes no `X.Y.Z` tag, a bare variant such as `-alpine`, or no tag. `dclint` rule `service-image-require-explicit-tag` rejects `latest`, `stable`, and no tag. Format `[registry/][project/]image[:tag|@digest]` (<https://docs.docker.com/reference/compose-file/services/>).
- **Required** resolve the tag at run time, Docker Hub images only, never from memory (<https://docs.docker.com/reference/api/hub/latest/operations/ListRepositoryTags/>):
  - List `https://hub.docker.com/v2/namespaces/<namespace; library for official>/repositories/<repo>/tags?page_size=100&name=<requested version>` (the request is a `major` or `major.minor`; none → omit `name=`) with WebFetch (the endpoint answered in a local test).
  - Page through `next` until null, at most 10 pages; cap reached with no match → ask the user.
  - Keep tags matching `^\d+\.\d+\.\d+(-<variant>)?$`; an image that publishes only `X.Y` tags (no `X.Y.Z` form in the listing) → use the highest `^\d+\.\d+(-<variant>)?$` tag, the most specific one it offers. This drops `latest`, `stable`, short tags, and `-rc`, `-beta`, `-alpha` forms. The variant matches the image the app needs (default: none, else the repo's slim form). With a requested version, keep only tags whose leading version parts equal it (`16` keeps `16.x`, never `1.16`).
  - Take the highest by numeric major, minor, patch comparison, not by `last_updated`; the API documents no sort order.
  - A tag already in an existing file that matches the pattern stays; resolve only new or non-exact ones.
- **Required** another registry, a failed lookup, or an unverifiable version → ask the user (recommended: the tag they name); `--yes`: leave the image unset and list it under `Open:`; never fall back to a remembered tag.
- **Recommended** `docker compose config --resolve-image-digests` exists to lock digests; this skill pins tags, not digests, because these are the repo's own images and Dependabot bumps the readable tags (a container action's image is the exception, handled by `build-github-action`).

## Plain Compose

- **Required** no top-level `version:`; it is obsolete and Compose warns (<https://docs.docker.com/reference/compose-file/version-and-name/>); `dclint` rule `no-version-field`.
- **Required** `depends_on` conditions only `service_started`, `service_healthy`, or `service_completed_successfully`; `service_healthy` needs a `healthcheck` on the dependency (<https://docs.docker.com/reference/compose-file/services/>).
- **Required** `healthcheck.test` starts with `NONE`, `CMD`, or `CMD-SHELL`; a string means `CMD-SHELL` (same page).
- **Required** each backing service carries a `healthcheck` whose `test` comes from that image's official docs page fetched at run time, never from memory; its credentials come via `secrets` or `${VAR:?err}`, never inline; a data-store port is not published unless the user asked, else bound to `127.0.0.1`.
- **Required** secrets defined in top-level `secrets` and granted per service in the long syntax; the mount defaults to `/run/secrets/<source>` (same page).
- **Required** `container_name` only when needed: it caps the service at one container and must match `[a-zA-Z0-9][a-zA-Z0-9_.-]+` (same page).
- **Required** with both `mem_limit` and `deploy.resources.limits.memory`, the values agree; set one (same page).
- **Required** an `external: true` network or volume carries no attribute but `name` (<https://docs.docker.com/reference/compose-file/networks/>, <https://docs.docker.com/reference/compose-file/volumes/>).
- **Required** no `build` and `image` together unless the image is the build tag (`dclint` rule `no-build-and-image`).
- **Recommended** top-level `name:` for the project name (`dclint` rule `require-project-name-field`).
- **Recommended** service, network, and volume keys lowercase, hyphen or underscore separated, named for the role (`api`, `db`, `cache`). No official naming convention exists; the `container_name` pattern above is the only documented constraint.
- **Recommended** `restart: unless-stopped` for long-running services, `on-failure[:n]` for jobs; the default is `no`, never written (<https://docs.docker.com/reference/compose-file/services/>).
- **Recommended** a `healthcheck` on every service something depends on, with only the `interval`, `timeout`, `retries`, and `start_period` values that differ from the defaults (<https://docs.docker.com/reference/compose-file/services/>).
- **Recommended** secrets: `file:` secrets and the `_FILE` variable convention the official postgres and mysql images support; no sensitive data in environment variables; secrets are Linux containers only (<https://docs.docker.com/compose/how-tos/use-secrets/>, <https://docs.docker.com/compose/how-tos/environment-variables/best-practices/>).
- **Recommended** env handling: `env_file` paths relative to the compose file, the last file wins, `environment` overrides `env_file`, `required: false` skips a missing file (<https://docs.docker.com/reference/compose-file/services/>); `${VAR:?err}` for mandatory values, `${VAR:-default}` for defaults, `$$` for a literal `$` (<https://docs.docker.com/reference/compose-file/interpolation/>); separate `.env` per environment.
- **Recommended** networks: a dedicated named network per trust boundary; `internal: true` isolates a network from outside connectivity; with no declaration Compose creates an implicit `default` network (<https://docs.docker.com/reference/compose-file/networks/>).
- **Recommended** volumes: a top-level named volume for persistent data, granted per service; a bind mount only for a host path the app must see. Compose creates a missing named volume on `up`; the docs give no general named-versus-bind rule, so this is our default (<https://docs.docker.com/reference/compose-file/volumes/>).
- **Recommended** resource limits: `deploy.resources.limits` (`cpus`, `memory`) or `mem_limit`; ask the values, never invent them (<https://docs.docker.com/reference/compose-file/services/>).
- **Recommended** `profiles` for optional services; a service without a profile always starts (<https://docs.docker.com/reference/compose-file/services/>).
- **Recommended** log rotation with `logging` (`driver: json-file`, `options` `max-size` and `max-file`), and top-level `x-` extension fields with YAML anchors for repeated blocks (<https://docs.docker.com/reference/compose-file/services/>, <https://docs.docker.com/reference/compose-file/extension/>).
- **Recommended** hardening where the image allows: `init: true`, `read_only: true`, `cap_drop: [ALL]`, `security_opt: [no-new-privileges:true]` (same page).
- **Recommended** bind published ports to an interface with long syntax (`published: 8080`, `target: 80`, `host_ip: 127.0.0.1`) unless public exposure is intended (`dclint` rule `no-unbound-port-interfaces`).

## Gaps

- Exact `dclint` exit-code numbers and `--fix` coverage are not documented; the auto-fixable count appears in its output.
