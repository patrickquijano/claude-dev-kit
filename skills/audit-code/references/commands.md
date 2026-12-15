# Commands

Run each row by name; every command is read-only (git, or `test -L`). `<base>` is the scope base chosen below; each `<path>` is one validated, scoped path. A lookup marked optional may fail without stopping the run. The `changed` and `diff` rows need Git 2.24+ for `--end-of-options`.

| Name | Command | Purpose |
| --- | --- | --- |
| `root` | `git rev-parse --show-toplevel` | Repo root (preloaded in Context); a non-zero exit gives `Result: stopped`, `Stopped: 1: not a git repository` |
| `default-branch` | `git symbolic-ref --short refs/remotes/origin/HEAD` | Default branch as `origin/<name>`; optional; the value must pass the ref check of `## Path and ref checks` |
| `merge-base` | `git merge-base HEAD <default-branch>` | Commit where the branch left the default branch; optional |
| `show-prefix` | `git rev-parse --show-prefix` | Working directory relative to Root; the output must be empty (the run is at the repository root), else `Stopped: 1: run from the repository root`; covered by `Bash(git rev-parse *)` |
| `head` | `git rev-parse HEAD` | Current commit |
| `upstream-base` | `git merge-base HEAD @{upstream}` | Commit where the local default branch left its pushed tip; optional |
| `tracked` | `git ls-files` | Entire-codebase file list only; never the membership source for caller, callee, or `Need:` reads (use `tracked-path`) |
| `tracked-path` | `git ls-files -- ':(literal)<path>'` | Run by the reviewer on each caller, callee, or `Need:` path before reading it, after the path check of `## Path and ref checks`, and by the skill in step 1a for path tokens holding `[ ] ( )`, before `untracked-path`; non-empty output means tracked, empty means not tracked, so do not read it |
| `untracked` | `git ls-files --others --exclude-standard` | New files not yet tracked |
| `untracked-path` | `git ls-files --others --exclude-standard -- ':(literal)<path>'` | Run by the skill in step 1a on a path token holding `[ ] ( )` that `tracked-path` returned empty for; non-empty output means an untracked file or a directory prefix, empty means not found (an ignored path is hidden by `--exclude-standard`) |
| `changed` | `git diff --name-only --diff-filter=d --end-of-options <base>` | Tracked files changed between `<base>` and the working tree, staged and unstaged, deleted paths excluded |
| `diff` | `git diff --no-color --no-ext-diff --no-textconv --end-of-options <base> -- ':(literal)<path>'` | The diff the reviewers read; one quoted `':(literal)<path>'` per scoped path |
| `deleted` | `git ls-files --deleted` | Tracked paths missing from the working tree |
| `symlink-tracked` | `git ls-files -s -- ':(literal)<path>'` | One quoted `':(literal)<path>'` per path; mode `120000` marks a tracked symlink, mode `160000` a gitlink; match only the output line whose path equals the checked path |
| `symlink-untracked` | `test -L '<path>'` | Optional; despite its name it runs on every scoped path, tracked or untracked, and, per `## Path and ref checks`, on its ancestor directories, because a tracked file can be replaced by a working-tree symlink while its index mode stays `100644`; exit 0 marks a symlink and exit 1 is the normal not-a-symlink answer, never a failure or a stop; run only on a path that passed the path check of `## Path and ref checks` |
| `hashes` | `git hash-object --no-filters -- '<path>'` | One quoted `'<path>'` argument per scoped path and one hash per path, in the order given, for the file-changed safety stop |

## Path and ref checks

- Path: matches `[A-Za-z0-9._/@+()\[\]-]`, has no `..` segment, starts with neither `/` nor `-`, and reaches git or `test -L` as one quoted argument; any other path is listed by name under `Open:` and skipped.
- Pathspec: every path argument is single-quoted as one argument (the whole pathspec for pathspec rows), because the shell reads `(` as syntax. Every row that takes a pathspec (`tracked-path`, `untracked-path`, `symlink-tracked`, `diff`) sends each path as `':(literal)<path>'` after `--`, because git reads `[id]` in a pathspec as a glob, while `hashes` and `symlink-untracked` take a plain file path and keep the raw path, because a `:(literal)` prefix would break them.
- Symlink check: a path fails it when it is a symlink (`symlink-tracked` mode `120000`, or `symlink-untracked` exit 0 on any scoped path, tracked or untracked) or when it sits under a symlinked ancestor directory, because it can point outside the repo. Run the symlink rows on the path and on every ancestor directory up to Root; a symlink at any of them fails the path, which is listed by name under `Open:`. Within the single pass of step 2a, check each distinct ancestor directory once and reuse the result; step 5 and step 6 run the check afresh, with no cached result.
- Ref: `<default-branch>` matches `^origin/[A-Za-z0-9._/@+-]+$`, has no `..` segment, and does not start with `-`; else it is a failed optional lookup (base stays `head`) and the ref is named under `Open:`.
- Safe read path: repo-relative, passes the path check above, is not a sensitive name (`## Sensitive names`), passes the symlink check (the path and its ancestors), is a regular file under Root, and is never under `.git/`.

## Scope base

- **Git diff**: `<base>` is `head`; files are `changed` plus `untracked`.
- **Recent changes**: `<base>` is `merge-base`. When `merge-base` equals `head` (the run is on the default branch), `<base>` is `upstream-base`; that equality is only a proxy for "on the default branch", and a failed `default-branch` lookup keeps `<base>` as `head`. A failed optional lookup leaves `<base>` as `head` (working tree only) and goes under `Open:`. Files are `changed` plus `untracked`.
- **Entire codebase**: files are `tracked`; `<base>` is the empty tree `4b825dc642cb6eb9a060e54bf8d69288fbee4904`, the SHA-1 empty tree id, so every line of a tracked file is a changed line and findings can anchor to it; in a SHA-256 repository the reviewers' `diff` row fails at step 3 with git's error, and the failure goes under `Open:`.
- An untracked file has no diff: every line of it counts as inside the scope.

## Sensitive names

Never read these, in any scope; list each by name under `Open:`: `.env*`, `*.env`, `*.pem*`, `*.key*`, `*.p12`, `*.pfx`, `id_rsa*`, `id_ed25519*`, `id_ecdsa*`, `id_dsa*`, `*.ppk`, `*.kdbx`, `*.keychain*`, `.dockercfg`, `.dockerconfigjson`, `*.pkcs12`, `service-account*.json`, `*.keystore`, `.netrc`, `.npmrc`, `*credentials*`, `.envrc`, `.git-credentials`, `.pgpass`, `.pypirc`, `.htpasswd`, `*.p8`, `*.jks`, `*.gpg`, `*.tfstate*`, `*.tfvars*`, `*secret*`, `*password*`, `*passwd*`, `*kubeconfig*`, `.docker/config.json`, `.kube/config`, `.aws/config`, `*.asc`, `auth.json`, `.vault-token`, `.s3cfg`, `.boto`, `.my.cnf`, `_netrc`, `*.pk8`, `.vault_pass`, `*.token`, `.yarnrc.yml`, `.yarnrc`, `pip.conf`, `.config/gh/hosts.yml`, `.terraformrc`, `terraform.rc`, `gradle.properties`, `.git/config`, `*.ovpn`, `.bash_history`, `.zsh_history`, `.psql_history`, `.mysql_history`, `.python_history`, `.node_repl_history`, `client_secret*.json`, `serviceAccountKey.json`, `firebase-adminsdk-*.json`, `env.*`, `local.settings.json`, `.dev.vars`, `wp-config.php`, `appsettings.*.json`, `known_hosts`, `.ssh/*`, and anything under `.secrets/`. The list is best-effort: a name not listed may still be sensitive. Patterns match the basename and any path segment, case-insensitively; a multi-segment entry matches by trailing path suffix. A name with a trailing `.bak` or `.old` is also checked as its base name (`id_rsa.bak` as `id_rsa`). Entries that overlap a wildcard are kept for readability. Over-dropping is the safe side; each dropped path is listed by name under `Open:`.

## Build and script names

A finding in one of these files stays out of the write scope unless the user named that exact path in the arguments, because a fix there runs on every build or install: `*.sh`, `*.bash`, `*.zsh`, `*.bat`, `*.cmd`, `*.ps1`, `Makefile`, `GNUmakefile`, `justfile`, `Rakefile`, `package.json`, `setup.py`, `setup.cfg`, `pyproject.toml`, `Dockerfile*`, `Jenkinsfile`, `Gemfile`, `*.gradle`, `*.gradle.kts`, `pom.xml`, `Cargo.toml`, `build.rs`, `CMakeLists.txt`, `tox.ini`, `noxfile.py`, `.pre-commit-config.yaml`, `.gitlab-ci.yml`, `*.csproj`, `*.cmake`, `*.mk`, `build.sbt`, `Pipfile`, `Vagrantfile`, `Taskfile*`, `conftest.py`. The extension globs and the named files match the basename case-insensitively. Any path under `.github/workflows/`, `.husky/`, or `.circleci/` stays out of the write scope on the same terms, because those folders run on CI or on a git event; naming a dot-directory prefix such as `.github` does not unlock them, only the exact file path does.

## Binary names

Dropped from the scope before the cap count and listed by name under `Open:`; matched case-insensitively on the extension; the list is a best-effort minimum: images `.png .jpg .jpeg .gif .webp .ico .bmp`, fonts `.woff .woff2 .ttf .otf .eot`, archives `.zip .tar .gz .tgz .bz2 .xz .7z .jar`, media and compiled files `.mp4 .mp3 .wasm .sqlite .class .pyc .exe .dll .so .dylib`, and `.pdf`.
