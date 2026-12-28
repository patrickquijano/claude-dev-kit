# Package managers

Checked against each tool's `--help` or official docs. A row marked _verify_ was not confirmed; check the tool's docs before relying on it. Manager missing here → find its official docs and use them from the Projects step of `SKILL.md` on; never edit this file from a run.

## Detect, list, upgrade

Format: manager — detect files — list outdated (read-only) — upgrade one package (updates manifest + lockfile) — notes.

- npm — `package.json` + `package-lock.json` — `npm outdated --json` (Current/Wanted/Latest) — `npm install <pkg>@<version>` — a major bump needs the explicit version or `@latest`. <https://docs.npmjs.com/cli/commands/npm-outdated>
- pnpm — `package.json` + `pnpm-lock.yaml` — `pnpm outdated --format json` — `pnpm add <pkg>@<version>` — `pnpm update --latest <pkg>` rewrites the range. Exact pin (no `^`/`~`) → `pnpm add -E <pkg>@<version>` (`-D` for devDependencies), else the range widens to `^`. Overrides live in `pnpm-workspace.yaml` `overrides:`; to drop one, check `pnpm why <pkg>`, remove the entry, then `pnpm install` to relock. Run scripts with `pnpm run <script>`, never `pnpm -s <script>`. <https://pnpm.io/cli/outdated>
- Yarn 1 — `yarn.lock`, no `.yarnrc.yml` — `yarn outdated --json` (JSON lines; `--json` is a global flag in `yarn --help`) — `yarn upgrade <pkg>@<version>` — the `package.json` reference changes to match the given version. <https://classic.yarnpkg.com/en/docs/cli/upgrade>
- Yarn 2+ — `yarn.lock` + `.yarnrc.yml` — no outdated command; use the registry lookup below — `yarn up <pkg>@<version>` — <https://yarnpkg.com/cli/up>
- Bun — `bun.lock` (older `bun.lockb`) — `bun outdated` (no JSON) — `bun add <pkg>@<version>` — <https://bun.com/docs/cli/outdated>
- Composer — `composer.json` + `composer.lock` — `composer outdated --direct --format=json` — `composer require <vendor/pkg>:^<version> -W` — a major bump needs a new constraint. <https://getcomposer.org/doc/03-cli.md>
- pip — `requirements*.txt`, no lockfile — `pip list --outdated --format=json`, then keep only packages declared in the requirements files (it also lists transitive and unrelated environment packages) — set `<pkg>==<version>` in the requirements file, then `pip install -r <file>` in the project's active virtual environment (active when `VIRTUAL_ENV` is set, or `<project>/.venv/bin/python` exists, then use it; otherwise skip the install, list it under `Open:`, and report that project's checks as `skipped (no venv)`, never as pass) — no lockfile, so the requirements file is edited directly. <https://pip.pypa.io/en/stable/cli/pip_list/>
- uv — `pyproject.toml` + `uv.lock` — `uv tree --outdated --frozen` (`--frozen` keeps `uv.lock` untouched) — `uv add "<pkg>>=<version>"` — `uv lock --upgrade-package <pkg>` stays within the existing constraint. <https://docs.astral.sh/uv/reference/cli/>
- Poetry — `pyproject.toml` + `poetry.lock` — `poetry show --outdated --top-level --format json` — `poetry add <pkg>@^<version>` — `poetry update` never edits `pyproject.toml`. <https://python-poetry.org/docs/cli/>
- Bundler — `Gemfile` + `Gemfile.lock` — `bundle outdated --parseable` — set the `Gemfile` constraint, then `bundle update --conservative <gem>` — <https://bundler.io/man/bundle-outdated.1.html>
- Cargo — `Cargo.toml` + `Cargo.lock` — no stable outdated command; `cargo update --dry-run` shows compatible updates, registry lookup for the rest — `cargo add <crate>@<version>` — `cargo outdated` and `cargo upgrade` are third-party; use only when installed. <https://doc.rust-lang.org/cargo/commands/>
- Go — `go.mod` + `go.sum` — `go list -m -u -json all` (`Update` field; drop entries with `"Indirect": true`) — `go get <module>@<version>`, then `go mod tidy` — `Update` stays within the major version. A major version is a new module path (`/v2`): probe `https://proxy.golang.org/<module>/v<N+1>/@latest`; upgrading means changing every import. <https://go.dev/ref/mod>
- .NET — `*.csproj` or `Directory.Packages.props` — `dotnet list package --outdated --format json` — `dotnet add package <id> --version <version>` — central package management: edit the version in `Directory.Packages.props`. <https://learn.microsoft.com/dotnet/core/tools/dotnet-list-package>
- Maven — `pom.xml` — `mvn org.codehaus.mojo:versions-maven-plugin:display-dependency-updates` (text) — `mvn org.codehaus.mojo:versions-maven-plugin:use-dep-version -Dincludes=<group>:<artifact> -DdepVersion=<version>` — snapshots excluded by default. <https://www.mojohaus.org/versions/versions-maven-plugin/>
- Gradle — `build.gradle(.kts)`, `gradle/libs.versions.toml` — no built-in command; registry lookup (the ben-manes versions plugin is third-party; use only when applied) — edit the version catalog or build file; lockfiles: `--update-locks <group>:<artifact>` — <https://docs.gradle.org/current/userguide/dependency_versions.html>
- Dart / Flutter — `pubspec.yaml` + `pubspec.lock` — `dart pub outdated --json` — `dart pub add <pkg>:^<version>` — <https://dart.dev/tools/pub/cmd/pub-outdated>
- Swift PM — `Package.swift` + `Package.resolved` — `swift package update --dry-run` — edit `Package.swift`, then `swift package update <pkg>` — <https://www.swift.org/documentation/package-manager/>
- Mix — `mix.exs` + `mix.lock` — `mix hex.outdated` — edit `mix.exs`, then `mix deps.update <pkg>` — <https://hexdocs.pm/hex/Mix.Tasks.Hex.Outdated.html>

## Safe names

A package, crate, gem, module, or artifact name must match `^(?!.*(?:\.\.|:\/\/|\/\/))@?[A-Za-z0-9][A-Za-z0-9._/:~-]*$`, so it holds no `..`, `//`, or `://` and an `@` only as its first character; a version must match `^[0-9A-Za-z][0-9A-Za-z._+~-]*$`. Test them before the first command row or URL that holds them, and put each accepted value in single quotes. A name that fails is never passed to a shell, so a leading `-`, a space, a quote, `;`, `|`, `&`, `$`, a backtick, or a newline can never become a flag or a second command. A workspace member name (`-w`, `--filter`, `yarn workspace`) must match the name regex too; otherwise skip that member's packages.

## Keep the existing specifier prefix

This section overrides the upgrade-command rows above. A bare add or upgrade rewrites the specifier with the manager's default prefix (`^`). Read the recorded specifier first and keep its form (pip: keep the operator in the requirements file, `==`, `~=`, or `>=`, and change only the version): a range with a prefix (`~1.2.0`, `>=1.2`) → pass the same prefix with the new version (`<pkg>@~<version>`); an exact pin → the manager's exact flag (`-E` for npm, pnpm, Yarn 1, and Bun; Yarn 2+ writes an explicit range as given). A prefix the manager cannot express → list it under `Open:` and keep the manager's output.

## Frozen install

Install from the lockfile with the command for the project's manager (`frozen-install` in `commands.md`). Never an install that rewrites the lockfile. _verify_ rows: check the tool's docs first.

- npm — `npm ci`
- pnpm — `pnpm install --frozen-lockfile`
- Yarn 1 — `yarn install --frozen-lockfile`
- Yarn 2+ — `yarn install --immutable`
- Bun — `bun install --frozen-lockfile`
- Composer — `composer install`
- pip — `pip install -r <file>` in the project's active virtual environment (active when `VIRTUAL_ENV` is set, or `<project>/.venv/bin/python` exists, then use it; otherwise skip the install, list it under `Open:`, and report that project's checks as `skipped (no venv)`, never as pass)
- uv — `uv sync --frozen`
- Poetry — `poetry install`
- Bundler — `bundle install` (lockfile respected; `bundle config set frozen true` only when asked)
- Cargo — `cargo build --locked`
- Go — `go mod download`
- .NET — `dotnet restore --locked-mode` (needs `packages.lock.json`; else `dotnet restore`)
- Maven, Gradle — no separate install; the build resolves from the pinned versions
- Dart / Flutter — `dart pub get --enforce-lockfile` _verify_
- Swift PM — `swift package resolve --force-resolved-versions` _verify_
- Mix — `mix deps.get`

## Workspace members

Upgrade a package in the member that declares it, never the root, unless the root declares it.

- npm — `npm install <pkg>@<version> -w <workspace>` — <https://docs.npmjs.com/cli/using-npm/workspaces>
- pnpm — `pnpm --filter <workspace> add <pkg>@<version>` — <https://pnpm.io/filtering>
- Yarn — `yarn workspace <workspace> add <pkg>@<version>` — <https://yarnpkg.com/cli/workspace>
- Bun — run `bun add <pkg>@<version>` in the member directory — <https://bun.com/docs/install/workspaces>

## Latest stable version

Registry lookup over HTTP (WebFetch or `curl -s`). Skip versions with a pre-release suffix (`-alpha`, `-beta`, `-rc`, `.dev`, `a1`, `b1`, `rc1`).

- npm — `https://registry.npmjs.org/<pkg>/latest` → `version`
- PyPI — `https://pypi.org/pypi/<pkg>/json` → `info.version` (check it has no pre-release suffix)
- Packagist — `https://repo.packagist.org/p2/<vendor>/<pkg>.json` → first stable `packages["<vendor>/<pkg>"][].version`
- crates.io — `https://crates.io/api/v1/crates/<crate>` → `crate.max_stable_version` (send a `User-Agent` header)
- Go — `https://proxy.golang.org/<module>/@latest` → `Version` (module path case-encoded: uppercase → `!` + lowercase)
- NuGet — `https://api.nuget.org/v3-flatcontainer/<id lowercase>/index.json` → last `versions[]` entry without `-`
- Maven Central — `https://repo1.maven.org/maven2/<group as path>/<artifact>/maven-metadata.xml` → `<release>` (the search API can be stale)
- RubyGems — `https://rubygems.org/api/v1/versions/<gem>/latest.json` → `version`
- Hex — `https://hex.pm/api/packages/<pkg>` → `latest_stable_version`
- pub.dev — `https://pub.dev/api/packages/<pkg>` → `latest.version`
