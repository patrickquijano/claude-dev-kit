# Commands

Run by name; never alter flags. Versions come from the resolver; a pinned number never appears in this skill.

| Name | Command | Purpose |
| --- | --- | --- |
| `git-root` | `git rev-parse --show-toplevel` | Fails outside a git repo (preloaded) |
| `sdks` | `dotnet --list-sdks` | Installed SDKs (preloaded) |
| `releases` | `curl -fsS https://builds.dotnet.microsoft.com/dotnet/release-metadata/releases-index.json` | Channels; pick the highest `active` channel with a stable `latest-sdk` |
| `scratch` | `mktemp -d` | Scratch dir for the scaffold |
| `collisions` | `diff -rq -x .git -x bin -x obj "<scratch>" "<root>"` | Run after the scaffold and before `move-files`; each `Files ... differ` or type-mismatch line is a collision; exit 1 = differences found, not a failure, so read the output |
| `move-files` | `cp -Rn "<scratch>/." "<root>"` | Copy the scaffold from the scratch dir into the repo root without overwriting; collisions come from the `collisions` row run first (a colliding file is never overwritten; it is listed under `Open:` with the change it would take), and `cp -n` itself lists none; a non-zero exit (GNU `cp` 9.2+ exits 1 when it skips a file) only means skipped collisions already listed, so judge success from the `collisions` list |
| `pkg-latest` | `dotnet package search <id> --exact-match --format json` | Latest stable version of a package; fallback registry row |
| `new-global` | `dotnet new globaljson --sdk-version <v> --roll-forward latestFeature` | Write `global.json` |
| `new-gitignore` | `dotnet new gitignore` | Write `.gitignore`; scaffold mode only, in step 6 with the scratch dir as the working directory |
| `new-sln` | `dotnet new sln --format slnx --name <RepoNamePascalCase>` | Solution file |
| `new-proj` | `dotnet new <template> --output <dir> --name <name>` | Create each project |
| `sln-add` | `dotnet sln add <csproj>` | Add a project to the solution |
| `add-ref` | `dotnet add <csproj> reference <csproj>` | Project reference |
| `add-pkg` | `dotnet add <csproj> package <id>` | Package (version lives in `Directory.Packages.props`) |
| `build` | `dotnet build -warnaserror` | Build with warnings as errors |
| `test` | `dotnet test` | Run all tests |
