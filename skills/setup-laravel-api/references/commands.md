# Commands

Run by name; never alter flags. Versions come from the resolver; a pinned number never appears in this skill.

| Name | Command | Purpose |
| --- | --- | --- |
| `git-root` | `git rev-parse --show-toplevel` | Fails outside a git repo (preloaded) |
| `php-version` | `php --version` | Fails when PHP is missing (preloaded) |
| `composer-check` | `command -v composer` | Fails when Composer is missing |
| `scratch` | `mktemp -d` | Scratch dir for the scaffold |
| `latest` | `composer show <pkg> --latest --format=json` | Latest stable version of a package; fallback registry row |
| `available` | `composer show --all --available <pkg>` | Versions and PHP requirements of a package |
| `create` | `composer create-project laravel/laravel <scratch> --no-scripts` | Scaffold into the scratch dir; `--no-scripts` skips the post-create scripts that write `.env` and an app key; never `laravel new --force` |
| `collisions` | `diff -rq -x .git -x vendor -x node_modules "<scratch>" "<root>"` | Run after the scaffold and before `move-files`; each `Files ... differ` or type-mismatch line is a collision; exit 1 = differences found, not a failure, so read the output |
| `move-files` | `cp -Rn "<scratch>/." "<root>"` | Copy the scaffold from the scratch dir into the repo root without overwriting; collisions come from the `collisions` row run first (a colliding file is never overwritten; it is listed under `Open:` with the change it would take), and `cp -n` itself lists none; a non-zero exit (GNU `cp` 9.2+ exits 1 when it skips a file) only means skipped collisions already listed, so judge success from the `collisions` list |
| `require` | `composer require <pkg>` | No constraint: stable by default; `--dev` for dev tools |
| `artisan` | `php artisan <command>` | Framework commands (`install:api`, `scalar:install`, `boost:install`, `stub:publish`) |
| `pint` | `vendor/bin/pint --test` | Style check without changes |
| `pest` | `vendor/bin/pest` | Run the tests |
| `route-list` | `php artisan route:list` | Confirm routes (`/` 204, `/scalar` gated) |
| `generator-check` | `php artisan <generator-command>` | Picked OpenAPI generator's own artisan command, cited by URL (none picked: skipped) |
