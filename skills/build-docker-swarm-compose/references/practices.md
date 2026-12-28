# Practices

Sources are Docker docs unless noted. **Required** = always applied; **Recommended** = applied only when the input or a user answer asks for it, else not applied; list it under `Skipped practices:` only when a finding's fix needed it. The target is always Compose Deploy (Swarm stack, `docker stack deploy`). `dclint` rule names are from <https://github.com/zavoloklom/docker-compose-linter/blob/main/docs/rules.md>.

Critical rules, restated from `SKILL.md`:

- Every service drops all capabilities (`cap_drop: [ALL]`; update mode: `flow.md` `## Draft`, and always on a service the run adds) and adds back only a capability the input, a user answer, or the image's official docs (fetched at run time) state it needs. Unverifiable need → ask, recommended: none; `--yes` adds none and lists it under `Open:` as untested.
- Every image is pinned to the most specific stable tag from a Docker Hub lookup at run time, never `latest`, never from memory.
- Every top-level secret and config keeps a stable snake_case key and sets `name: <key>_${<KEY_UPPER>_SHA12:?err}`; services reference only the key.
- Never read, print, or hash a secret file; the hash command is printed for the user to run.

## Contents

- Swarm stack · File names · Long syntax · Defaults · Image tags · Hardening · Secrets and configs · Swarm lint triage · Gaps

## Swarm stack

Deploy command: `docker stack deploy -c <file> <stack>` from a manager; repeat `-c` to merge a base file and overrides; `--with-registry-auth` for private registries; the deploy is detached by default (<https://docs.docker.com/reference/cli/docker/stack/deploy/>).

- **Required** images come from a registry; `build:` is ignored ("Ignoring unsupported options: build"), so build, tag with the registry address, and push first (<https://docs.docker.com/engine/swarm/stack-deploy/>).
- **Required** no top-level `name:`: `docker stack config` rejects it (`additional property 'name' is not allowed`, verified locally); the stack name comes from the deploy command and prefixes service, network, and volume names (<https://docs.docker.com/reference/cli/docker/stack/deploy/>).
- **Required** no top-level `version:`; the field is obsolete (<https://docs.docker.com/reference/compose-file/version-and-name/>), and a Swarm file without it passed `docker stack config` in a local test.
- **Required** no `extends` and no `links` (`extends` is unsupported under `stack deploy`; `links` prints "Ignoring unsupported options: links") (<https://docs.docker.com/reference/compose-file/services/>, <https://docs.docker.com/reference/cli/docker/stack/deploy/>).
- **Required** secrets: `file:` or `external: true`; secrets sourced from `environment` are not supported by `stack deploy` (<https://docs.docker.com/reference/compose-file/secrets/>).
- **Required** `deploy` keys limited to `replicas`, `placement` (`constraints`, `preferences`), `update_config` and `rollback_config` (`parallelism`, `delay`, `failure_action`, `order`, `monitor`, `max_failure_ratio`), `restart_policy` (`condition` of `none`, `on-failure`, or `any`; `delay`, `max_attempts`, `window`), `resources` (`limits`, `reservations`), `endpoint_mode`, `labels`, `mode` (<https://docs.docker.com/reference/compose-file/deploy/>).
- **Required** `rollback_config.failure_action` is `continue` or `pause`; `update_config.failure_action` may also be `rollback` (same page).
- **Required** never write the service `restart` field, which an unset `restart_policy` falls back to; set `deploy.restart_policy` only for a value that differs from its default (same page).
- **Required** long-syntax port `mode` is `ingress` (default, load-balanced) or `host` (published on every node) (<https://docs.docker.com/reference/compose-file/services/>).
- **Required** the stack file name follows File names; services are named for the role and keep their short names, since the stack name is the prefix (<https://docs.docker.com/reference/cli/docker/stack/deploy/>; naming itself is our convention, no official one exists).
- **Required** env handling: `${VAR:?err}` for mandatory values and `${VAR:-default}` for defaults, `$$` for a literal `$` (<https://docs.docker.com/reference/compose-file/interpolation/>); `docker stack config --skip-interpolation` only when piping its output to `stack deploy` or in `stack-validate-raw`, so `$${1}` is not interpolated twice (<https://docs.docker.com/reference/cli/docker/stack/config/>); no secret values in `environment`.
- **Required** `healthcheck.test` starts with `NONE`, `CMD`, or `CMD-SHELL`; a string means `CMD-SHELL` (<https://docs.docker.com/reference/compose-file/services/>).
- **Required** each backing service carries a `healthcheck` whose `test` comes from that image's official docs page fetched at run time, never from memory; its credentials come via `secrets`, never inline.
- **Required** an `external: true` network or volume carries no attribute but `name` (<https://docs.docker.com/reference/compose-file/networks/>, <https://docs.docker.com/reference/compose-file/volumes/>).
- **Recommended** `overlay` networks; `attachable: true` only when standalone containers must join (<https://docs.docker.com/reference/compose-file/networks/>).
- **Recommended** keep the file conservative: the stack-deploy tutorial says it uses the older Compose file format and the latest specification is not fully compatible (<https://docs.docker.com/engine/swarm/stack-deploy/>).
- **Recommended** pin a stateful service to a node with `placement.constraints` when it uses a local named volume (our recommendation: a local volume lives on one node) (<https://docs.docker.com/reference/compose-file/deploy/>).

## File names

- **Required** the stack file is a scoped file `compose.<scope-or-environment>.yaml`, the name asked. Never create `docker-compose.yml`, `docker-compose.yaml`, or any `.yml` file.
- **Recommended** `compose.swarm.yaml`: our convention, no official name exists; `-c` takes any path (<https://docs.docker.com/reference/cli/docker/stack/deploy/>).

## Long syntax

- **Required** every service entry below is a mapping, never the short string or list form; a short entry in an existing file is converted with the same meaning (<https://docs.docker.com/reference/compose-file/services/>):
  - `ports`: `target`, plus `published` when published, `host_ip` when bound to an interface.
  - `volumes`: `type`, `source`, `target`; `read_only` only when `true`. A tmpfs mount is `type: tmpfs` with `target`.
  - `secrets` and `configs`: `source`; `target`, `uid`, `gid`, `mode` only when set.
  - `env_file`: list items of `path`; `required` only when `false`.
  - `networks`: a mapping per network, `{}` when it has no attributes; `aliases` and similar only when asked.
- **Required** top-level `volumes`, `networks`, `secrets`, and `configs` entries carry only non-default attributes; an entry with none is written `<name>: {}`. A secret or config always carries `name:` (see Secrets and configs).

## Defaults

- **Required** never write a key whose value equals its documented default; a key the syntax requires (`type`, `target`) stays (<https://docs.docker.com/reference/compose-file/services/>, <https://docs.docker.com/reference/compose-file/deploy/>, <https://docs.docker.com/reference/compose-file/networks/>).
- **Required** confirmed defaults, omitted when equal: port `protocol: tcp`; Swarm port `mode: ingress`; `read_only: false`; `env_file` `required: true`; `internal: false`; `attachable: false`; `external: false`; `healthcheck` `interval: 30s`, `timeout: 30s`, `retries: 3`, `start_period: 0s`; Swarm `replicas: 1`; secret `target: /run/secrets/<source>`.
- **Required** Compose Deploy defaults, omitted when equal (<https://docs.docker.com/reference/compose-file/deploy/>): `mode: replicated`; `restart_policy` `condition: any`, `delay: 0`; `rollback_config` and `update_config` `failure_action: pause`, `monitor: 0s`, `order: stop-first`; `rollback_config` `delay: 0s`, `max_failure_ratio: 0`. Keys with no documented default (`parallelism`, `endpoint_mode`) follow the next item.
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
- **Recommended** `docker stack config` does not lock digests; this skill pins tags, not digests, because Dependabot bumps readable tags.

## Hardening

Update mode writes only the hardening values the input asks for and lists each missing Required one under `Open:` (`flow.md` `## Draft`). A service the run adds is hardened as in create mode.

Required:

- `cap_drop: [ALL]` on every service. `cap_add` only per the critical capability rule above; name the source in `Open:` or in the Output `Caps:` line.
- `read_only: true` with each writable path as a long-syntax `type: tmpfs` mount (or a named volume for data). A declined `read_only` goes under `Skipped practices:`.
- `user:` set to a non-root `uid:gid` the image's docs state, else asked (recommended: the image's documented non-root user). An image that must start as root gets its documented capabilities, usually those its entrypoint needs to drop privileges, only from docs fetched at run time. `--yes` adds none, even a documented one, and lists the service under `Open:` as untested.
- Never write `privileged`, `devices`, `network_mode`, `pid`, `ipc`, `userns_mode`, or a bind mount of the Docker socket or `/`.
- Never write `security_opt`: `docker stack deploy` ignores it (docker/cli unsupported list: <https://github.com/docker/cli/blob/master/cli/compose/types/types.go>), so `no-new-privileges` cannot be set this way (recorded under Gaps). `cap_drop`, `cap_add`, `read_only`, `init`, `user`, and `sysctls` are mapped by docker/cli (<https://github.com/docker/cli/blob/master/cli/compose/convert/service.go>).
- No published port on a data store unless asked; only the entry service publishes ports.
- Secrets over env vars.
- `deploy.resources.limits` with values asked, never invented; `--yes` leaves them unset and lists them under `Open:`.
- Backend and data networks `internal: true`.
- Overlay networks encrypted with `driver_opts: {encrypted: "true"}` (<https://docs.docker.com/engine/network/drivers/overlay/>; confirm the page at run time). A declined choice goes under `Skipped practices:`.

Recommended:

- `init: true`.
- `update_config: {order: start-first, failure_action: rollback}` with a `rollback_config` (our recommendation; the docs give options and defaults only).
- A `healthcheck` on every service so rolling updates wait for readiness (<https://docs.docker.com/reference/compose-file/services/>).
- Remove superseded secrets and configs after a successful deploy; Swarm secrets are immutable, so a changed hash creates a new one (<https://docs.docker.com/engine/swarm/secrets/>).

## Secrets and configs

Required:

- Each top-level secret and config key matches `[a-z][a-z0-9_]*` and stays stable across content changes.
- Source is `file:` or `external: true`, never `environment`.
- `name:` is always `<key>_${<KEY_UPPER>_SHA12:?err}` for both `file:` and `external: true` entries. `<KEY_UPPER>` is the key in upper case. For an external entry, the user creates it as `docker secret create <key>_<hash> <file>` or `docker config create <key>_<hash> <file>`.
- Service entries use the long syntax with `source: <key>` only. No `target` unless the image needs another file name, which then needs a stated reason. The mount name defaults to the key (docker/cli convert/service.go: <https://github.com/docker/cli/blob/master/cli/compose/convert/service.go>), so rotating content changes the Swarm name but not the container path.
- The hash command is printed for the user and never run by the skill: `export <KEY_UPPER>_SHA12=$(sha256sum <file> | cut -c1-12)` (`shasum -a 256` on macOS). The skill never reads, prints, or hashes a secret file.
- Credentials reach images through `_FILE` variables the image's docs support, from docs fetched at run time.
- A key longer than 51 characters is asked to be shortened: the full name is key + `_` + 12 characters, and the Swarm name length limit is unverified (conservative cap 64; recorded under Gaps).

Worked example:

```yaml
secrets:
  db_password:
    file: ./secrets/db_password.txt
    name: db_password_${DB_PASSWORD_SHA12:?err}
services:
  db:
    secrets:
      - source: db_password
```

## Swarm lint triage

`dclint` has no Swarm mode (unconfirmed: its docs and rules page name none; schema validation always runs and cannot be disabled). Run it with `--disable-rule` for each rule that contradicts a Required item above, and list each disabled rule under `Skipped practices:` with its reason:

- `require-project-name-field`: a Swarm file has no top-level `name:` (verified: `docker stack config` rejects it).
- `no-unbound-port-interfaces`: `ingress` publishes on every node; whether `stack deploy` honors a host IP is not confirmed, so the rule is disabled and the choice is reported.

A schema finding on a key the Required items allow (for example `deploy`) → report it under `Open:`, never remove the key to silence `dclint`. Errors exit nonzero, warnings fail only past `--max-warnings` (<https://github.com/zavoloklom/docker-compose-linter/blob/main/docs/cli.md>).

## Gaps

- The full list of keys `docker stack deploy` ignores is not documented in the pages read: only `build`, `links`, and `extends` are confirmed. `depends_on` is not stated for Swarm, so do not claim it is ignored and set no `depends_on` condition (`docker stack config` rejects the long form, `services.<name>.depends_on: must be a list`, verified locally, so write the short list form); `container_name` and `restart` are not stated for Swarm, so do not claim they are ignored, never write `restart` (`deploy.restart_policy` is the Swarm-native form), and prefer no `container_name`.
- `security_opt` is ignored by `docker stack deploy`, so `no-new-privileges` cannot be set in the stack file; the gap is reported under `Open:`.
- The minimum Docker Engine version for service `cap_drop`, and the stack-deploy conversion of `tmpfs` long-syntax mounts, are not confirmed in the pages read: write them and list them under `Open:`.
- The Swarm secret and config name length limit is unverified (conservative cap 64).
- The minimum Docker version for `docker stack config` is not stated in its docs.
- Exact `dclint` exit-code numbers and `--fix` coverage are not documented; the auto-fixable count appears in its output.
