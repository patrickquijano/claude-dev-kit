# Commands

| Name | Command | Purpose |
| --- | --- | --- |
| `repo-root` | `git rev-parse --show-toplevel` | Repository root (preloaded in Context) |
| `dirty-tree` | `git status --porcelain` | Uncommitted changes |
| `tool-check` | `command -v '<executable path or name>'` | Package manager installed (step 3). Single-quote the value; a project path holding `'` or a newline is unsafe: run no command with it and list the project under `Skipped:` as `unsafe path`. pip: `<project>/.venv/bin/python`, else `pip3`, else `pip`. Maven, Gradle: `<project>/mvnw` or `<project>/gradlew` first. The one that passes stands in for `pip` (a python path as `'<python>' -m pip`), `mvn`, or `gradle` in `managers.md` commands |
| `diff-stat` | `git diff --stat` | Changed-file summary |
| `checkpoint` | `git stash create` | Checkpoint commit before each package; empty output → `git rev-parse HEAD`; touches no stash list; pip: also record the package's installed version before the upgrade (`pip show '<package>'`; `validate.md` Revert) |
| `untracked-files` | `git ls-files --others --exclude-standard` | Untracked files recorded beside each checkpoint; a file absent from both counts as created by the step, except a lockfile that existed before it |
| `restore-files` | `git restore --source=<checkpoint sha> --worktree -- <file>` | Revert one changed file of a failed package to its checkpoint |
| `frozen-install` | the project's row in `managers.md` `## Frozen install` | Install from the lockfile without rewriting it |
