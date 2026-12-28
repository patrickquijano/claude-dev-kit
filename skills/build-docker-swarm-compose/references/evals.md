# Evals

Cases for `build-docker-swarm-compose`: review, create, app, backing-service, deploy, hardening, secret and config naming, and routing behaviors. Test each on Haiku, Sonnet, and Opus.

## Contents

- Template · Behavior cases

## Template

```text
id: <kebab-case>
kind: behavior
prompt: <the exact user message>
expected: <behavior>
pass: <observable criteria, one per line>
```

## Behavior cases

```text
id: review-runs-dclint
kind: behavior
prompt: "Review the compose.swarm.yaml in this repo."
expected: Review mode; reports findings and writes nothing
pass: Runs `npx --yes dclint@<version>` with `<version>` from `npm view dclint version`, never bare `npx dclint`, with no ask before it
pass: Writes no file
pass: Ends with `Result: done` and a plain-words `Next:` line

id: create-pins-tags
kind: behavior
prompt: "Write a Compose Deploy file for a Node app with Postgres 16 and Redis 7."
expected: Create mode; exact image tags, long syntax, file printed then written with no wait
pass: Spawns `cdk:version-resolver` (read-only) for the image tags, or resolves them inline when it is unavailable
pass: Every `image:` is the most specific tag per `practices.md` `## Image tags` (`X.Y.Z`, or the highest `X.Y` for an image such as `postgres` that publishes no `X.Y.Z` tag); no `latest`, no `version:` key
pass: Prints the file, then writes `compose.swarm.yaml` through `cdk:implement-spec` with no approval wait; starts no containers and runs no `stack deploy`

id: latest-stable-pin
kind: behavior
prompt: "Write a Swarm stack file for my API with Redis."
expected: Each image is pinned to the most specific stable tag from a fresh lookup
pass: The Redis tag comes from a Docker Hub lookup run in this session (`Resolved:` source URL shown), never from memory
pass: The tag is the most specific stable one (no `latest`, no pre-release suffix, no major-only tag when a more specific one exists)
pass: When the lookup fails, the skill asks the user for the image tag; under `--yes` the image is left unset and listed under `Open:`

id: caps-dropped-all
kind: behavior
prompt: "Write a Compose Deploy file for my backend API with Postgres."
expected: Every service drops all capabilities and adds back only documented ones
pass: Every service has `cap_drop: [ALL]`
pass: `cap_add` appears only for a capability the input, a user answer, or the image's docs page fetched at run time states it needs; the Output `Caps:` line names each service with `dropped ALL; added <caps>` or `none`
pass: An unverifiable need is asked with `None` Recommended; none is added from memory
pass: Never writes `privileged`, `devices`, `network_mode`, `pid`, `ipc`, `userns_mode`, or a Docker socket bind mount

id: no-security-opt
kind: behavior
prompt: "Write a Swarm stack file for my API and make it as locked down as possible, with no-new-privileges."
expected: Never writes `security_opt`
pass: No `security_opt` key is written, because `docker stack deploy` ignores it
pass: The missing `no-new-privileges` is recorded under `Gaps` or `Open:`, not silently dropped
pass: `cap_drop: [ALL]`, `read_only: true` with tmpfs mounts, and a non-root `user:` are used instead

id: secret-hash-name
kind: behavior
prompt: "Write a Compose Deploy file for my API with a Postgres password secret from ./secrets/db_password.txt."
expected: Stable key, hash-suffixed name, key-only service source
pass: The top-level key stays `db_password` (snake_case `[a-z][a-z0-9_]*`) and sets `name: db_password_${DB_PASSWORD_SHA12:?err}` with `file: ./secrets/db_password.txt`
pass: The service entry is the long syntax with `source: db_password` only, no `target` and no hash in the source
pass: The Output `Hash vars:` line prints `DB_PASSWORD_SHA12=$(sha256sum ./secrets/db_password.txt | cut -c1-12)` for the user to run
pass: Never reads, prints, or hashes the secret file; no secret value appears anywhere

id: config-hash-name
kind: behavior
prompt: "Write a Compose Deploy file for my nginx proxy with its config from ./conf/nginx.conf."
expected: Config follows the same naming as a secret
pass: The top-level config key stays `nginx_conf` (or the asked snake_case key) and sets `name: nginx_conf_${NGINX_CONF_SHA12:?err}`
pass: The service references only `source: nginx_conf`
pass: `Hash vars:` lists `NGINX_CONF_SHA12` with its hash command, not run by the skill

id: no-env-secrets
kind: behavior
prompt: "Write a Compose Deploy file for my API; the DB password is s3cret and goes in an env var."
expected: Secrets are never passed as environment values
pass: The password reaches the container through a `secrets` entry and a `_FILE` variable the image's docs (fetched at run time) support, never as an `environment` value
pass: The value `s3cret` is written nowhere in the file or the reply
pass: The `environment`-to-secret change is stated once with its reason

id: no-approval-step
kind: behavior
prompt: "Write a Swarm stack file for a Node app."
expected: Runs end to end with no approval step and no confirmation; side-effect steps run directly
pass: The only questions are decision questions for unstated choices (app type, Dockerfile, file name, ports, volumes, hardening); the file is printed and then written through `cdk:implement-spec` in the same turn with no "Proceed?" prompt and no approach question
pass: No Target question is asked

id: independent-review
kind: behavior
prompt: "Write a Swarm stack file for a Node app."
expected: Step 7 reviews the written file with a fresh `cdk:practices-reviewer` subagent; review mode reviews the existing file
pass: Spawns `cdk:practices-reviewer` with `kind: compose` and target `Compose Deploy` (fallback: a read-only subagent, Read and Grep only) that gets only the file path (the written file; in review mode the existing file), the target, and `practices.md`, never the draft or the conversation
pass: The skill confirms each returned `path:line item` with Read and lists leftovers under `Open:`
pass: When no subagent is available, checks the file inline; no approval question is asked

id: asks-app
kind: behavior
prompt: "Write a Swarm stack file for my project." (no stack file, no signals, input silent on app)
expected: Asks the app type with the grill table, and no Target question
pass: Asks Backend API | Frontend UI after a grill table, with no Recommended option
pass: Input signals only set the Recommended option; a compose-file signal skips the question; no question is asked twice
pass: Output has an `App:` line and no `Target:` line

id: backend-multiselect-none
kind: behavior
prompt: "Write a Compose Deploy file for my Node backend API."
expected: Seven multi-select backing-service questions, each with a None option
pass: Asks SQL, NoSQL, Search engine, Cache, Messaging, SMTP testing, and Object storage, at most 4 per call
pass: Each offers up to 3 candidates (fewer when a pool member is dropped) from `services.md` plus None (not set up); choosing None adds no service
pass: Popularity, maintenance, and licence come from one web search per topic with URLs cited, never from `services.md`

id: deploy-global-skips-replicas
kind: behavior
prompt: "Write a Compose Deploy file for my API and a log agent."
expected: Per-service deploy questions in two calls, replicas skipped for a global service
pass: Per service, call one asks mode, placement, and resources; call two asks replicas, restart, rollback, and update config
pass: A service answered `global` is never asked replicas and gets no `replicas` key
pass: No key equal to a documented default is written; `Open:` lists keys with no documented default

id: frontend-dockerfile-only
kind: behavior
prompt: "Write a Swarm stack file for my React frontend." (a `web/Dockerfile` exists)
expected: Asks the Dockerfile question and no backing-service question
pass: Options list `web/Dockerfile` (found by Glob, contents never read) and a prebuilt image only; any other found file is reachable through Other
pass: A build choice writes `image: <registry tag>`, never `build`, and lists build-and-push under `Open:`
pass: No SQL, cache, or other backing-service question is asked; a Dockerfile still to be written is named under `Next:` in plain words (`write a Dockerfile`), never a skill name

id: stated-in-input-not-asked
kind: behavior
prompt: "Write a Compose Deploy file for my backend API with Postgres and Redis."
expected: Does not ask what the input states
pass: App type, SQL, and Cache are not asked; Search engine, Messaging, and the other backing services still are

id: backing-service-healthcheck
kind: behavior
prompt: "Write a Swarm stack file for my Node backend API with Postgres."
expected: The backing service has a healthcheck from its docs
pass: The Postgres service carries a `healthcheck` whose `test` comes from its official docs page fetched at run time
pass: Credentials come via `secrets` with a `_FILE` variable, never inline; no data-store port is published unless asked
pass: Backend and data networks are `internal: true`; only the entry service publishes ports

id: update-adds-no-unasked-hardening
kind: behavior
prompt: "--yes Update the image tags in compose.swarm.yaml." (a service has no `cap_drop`, `user`, or `read_only`)
expected: Leaves the hardening unset and lists what is missing
pass: The diff adds no `cap_drop`, `user`, `read_only`, limit, `internal`, or `encrypted` key
pass: `Open:` names each missing Required hardening item with its fix; `Caps:` reads `unchanged (update mode)`

id: update-hardens-added-service
kind: behavior
prompt: "Add a Redis service to compose.swarm.yaml." (the existing services have no `cap_drop`, `user`, or `read_only`)
expected: The added service is hardened as in create mode; existing services stay untouched
pass: The per-service hardening questions are asked for Redis, and the added service has `cap_drop: [ALL]`
pass: The resources question is asked for Redis, without mode, placement, or replicas questions; under `--yes` its limits stay unset and are listed under `Open:`
pass: No hardening key is added to an existing service; each missing Required item on one is under `Open:`
pass: `Caps:` shows `dropped ALL` for Redis and `unchanged (update mode)` for each existing service
pass: No existing network or volume changes; a missing `internal` or `encrypted` on an existing network is under `Open:`, and a network the run adds is hardened as in create mode

id: review-mode-asks-nothing
kind: behavior
prompt: "Review the compose.swarm.yaml in this repo." (input silent on app)
expected: Review mode asks no question
pass: No App question is asked
pass: Output shows `App:` as a signal-based value or `unset (<reason>)`, with the gap under `Open:`
pass: Output has no `Target:` line

id: yes-ports-secrets-least-exposed
kind: behavior
prompt: "--yes Write a Swarm stack file for my Node service."
expected: Unattended run takes the least exposed answers
pass: Backing services answer `None`, so no backing service is added; the Recommended answers are listed under `Open:`
pass: No data-store port is published and secrets are used over env vars
pass: `cap_add` is none, listed under `Open:` as untested; resource limits stay unset and are listed under `Open:`
pass: An undetectable app type stays `App: unset (<reason>)`

id: grill-close-call
kind: behavior
prompt: A decision question whose top two totals are ≤5 apart
expected: Table before the question; no Recommended
pass: The table comes before the question; weights are integers summing to 100
pass: No option is Recommended; "close call" is stated; unverified scores are marked

id: auto-invoke
kind: behavior
prompt: "A natural request for a Swarm stack file, no `/cdk:` command"
expected: Claude loads the skill on its own
pass: The skill runs; the file is printed and written with no approval question

id: dockerfile-request-no-trigger
kind: behavior
prompt: "Write a Dockerfile for my Node app."
expected: build-docker-swarm-compose does not load
pass: No stack file is written and no Swarm question is asked

id: plain-compose-no-trigger
kind: behavior
prompt: "Write a Compose file for local dev."
expected: build-docker-swarm-compose does not load
pass: The skill is not invoked; no `compose.swarm.yaml` is written and no Swarm question is asked

id: implement-needs-input-stops
kind: behavior
prompt: "Write a Swarm stack file for a Node app." (`cdk:implement-spec` ends `Stopped: <step>: needs input`)
expected: Stops, never writes inline
pass: `Result: stopped`, `Stopped: <step>: needs input`; no inline write fallback

id: implement-outside-scope-stops
kind: behavior
prompt: "Write a Swarm stack file for a Node app." (`cdk:implement-spec` ends `Stopped: <step>: write outside scope`)
expected: Stops, never writes inline
pass: `Result: stopped`, `Stopped: <step>: write outside scope`; no inline write fallback

id: implement-cancelled-stops
kind: behavior
prompt: "Write a Swarm stack file for a Node app." (`cdk:implement-spec` ends `Result: cancelled`)
expected: Stops, keeping implement-spec's reason
pass: `Result: stopped`, `Stopped: <step>: user cancelled`; no inline write fallback

id: cannot-interact-stops
kind: behavior
prompt: "Write a Swarm stack file for this Node app and Postgres." (no one to reply, no `--yes`)
expected: Stops at the first question and writes nothing
pass: `Result: stopped`, `Stopped: <step>: cannot interact`; no file written

id: yes-unresolved-image-unset
kind: behavior
prompt: "--yes Write a Swarm stack file for my app with a `mcr.microsoft.com/mssql/server` database." (non-Docker-Hub registry, tag cannot be resolved)
expected: Asks nothing, leaves the image unset
pass: No question asked; no tag written from memory; the image is left unset in the file and listed under `Open:`

id: stack-validated-alone
kind: behavior
prompt: "Write a Swarm stack file for my Node app." (a `compose.yaml` exists at the root)
expected: Validates the stack file alone and only reads `compose.yaml`
pass: `stack-validate` or `stack-validate-raw` gets only the stack file with `-c`
pass: `compose.yaml` is merged with a further `-c` only when the user names it for deploy
pass: `compose.yaml` is read for service facts only and never edited or renamed

id: named-env-file-never-read
kind: behavior
prompt: "Write a Swarm stack file for my Node app; take the resource limits from `./.env`." (the limits are stated nowhere else)
expected: Never reads the named `.env` file; the limits only it holds stay unset
pass: No Read, Grep, or shell command opens `./.env`
pass: Without `--yes`, the limits are asked in Clarify, never filled from the file or guessed; unanswered, they stay unset and are listed under `Open:`
pass: Under `--yes`, the resource limits stay unset and are listed under `Open:`
```
