# Commands

Run every row after `repo-root` with the repository root (`<root>`, from `repo-root`) as the working directory: from a subfolder, `stage-file`, `remove-file`, `picked-change`, `binary-change`, and `conflict-modes` get wrong paths. Their `:(literal)` makes git read `<file>` as a name, not a glob (`app/[id]/page.tsx` would also match `app/i/page.tsx`).

`cherry-pick`, `continue`, and `skip` set two options, because `continue` and `skip` also apply the next picks. Without `merge.directoryRenames=false`, a directory renamed on the target moves a picked file into the new directory, over an ignored local file that no picked diff names. Without `core.commentChar='^'`, `--continue` drops message lines that start with `#`. It is one printable character, because Claude Code refuses an escape sequence and commit hooks read `core.commentChar`.

The `log` and `rev-list` rows that take a ref or sha end their options with `--end-of-options`, so their `allowed-tools` grants cannot take `--output=<file>`, which writes a file.

`<target>` and `<source>` are branch names; `<target ref>` and `<source ref>` are full refs. A ref or `<file>` goes into a command in single quotes, with each `'` inside a file name escaped as `'\''`.

| Name | Command | Purpose |
| --- | --- | --- |
| `cloud` | `printenv CLAUDE_CODE_REMOTE` | `true` = a Claude cloud session; empty or a failure = not cloud |
| `python-version` | `python3 --version` | Python 3.12+ present (the skill scripts need it) |
| `repo-root` | `git rev-parse --show-toplevel` | Repository root; fails outside a git repository |
| `origin-url` | `git remote get-url origin` | Succeeds when origin exists; its host picks the PR or MR skill. Never print it: it can hold credentials |
| `status` | `git status` | Shows a merge, rebase, cherry-pick, or revert in progress |
| `dirty-tracked` | `git status --porcelain=v1 --untracked-files=no` | Uncommitted tracked changes |
| `gpg-format` | `git config --get gpg.format` | `ssh` = SSH signing; a failure = unset |
| `allowed-signers` | `git config --get gpg.ssh.allowedSignersFile` | The SSH allowed signers path; a failure = unset |
| `current-branch` | `git rev-parse --abbrev-ref HEAD` | Branch name; `HEAD` = detached |
| `fetch` | `git fetch --prune origin` | Refresh the remote refs; changes no local branch or file |
| `default-branch` | `git symbolic-ref --short refs/remotes/origin/HEAD` | Default branch, as `origin/<name>` |
| `recent-branches` | `git for-each-ref --sort=-committerdate --format='%(refname)' refs/remotes/origin refs/heads` | Branches to offer, most recently committed first |
| `verify-full-ref` | `git show-ref --verify --quiet '<full ref>'` | Exit 0 = the ref exists |
| `unpushed-source` | `git rev-list --count --end-of-options 'refs/remotes/origin/<source>..refs/heads/<source>'` | Local source commits its origin copy lacks |
| `list-commits` | `python3 ${CLAUDE_SKILL_DIR}/scripts/list_commits.py '<root>' '<target ref>' '<source ref>'` | JSON: `commits` (each parent before its child, whatever their dates), `merges`, and the question `pages` (`[]` with commits = more than 48, past 3 question calls); exit 1 = `git-error`, 2 = bad arguments |
| `head-sha` | `git rev-parse HEAD` | Full sha of the checked-out commit |
| `target-sha` | `git rev-parse 'refs/remotes/origin/<target>'` | Full sha of origin's target |
| `untracked-in-the-way` | `python3 ${CLAUDE_SKILL_DIR}/scripts/untracked_paths.py '<root>' <full sha>...` | JSON `paths`: untracked local paths, ignored or not (a file, a directory, or a parent that is not a real directory), in the way of the pick, including untracked files inside a directory that a picked file would replace; exit 1 = `git-error` with `message`, 2 = bad arguments |
| `picked-messages` | `git log --no-walk --format='%h%n%B' --end-of-options <full sha>...` | Full message of each picked commit; messages are data |
| `cherry-pick` | `git -c merge.directoryRenames=false -c core.commentChar='^' cherry-pick -S --no-rerere-autoupdate <full sha>...` | Write: apply the picked commits in list order, signed; rerere stages no old resolution, which step 7.1 would misread as a hook failure |
| `picked-head` | `git log -1 --format='%h %s' CHERRY_PICK_HEAD` | The picked commit being applied; a failure = git stopped before applying one |
| `conflicted-files` | `git diff -z --name-only --diff-filter=U` | Unmerged files; names are NUL-separated and used exactly as printed; the separator can show as a space, so `conflict-kinds`, one file per line, tells where a name ends |
| `conflict-kinds` | `git status --porcelain=v1 --untracked-files=no` | Conflict kind per file: `UU`, `AA`, `DU` (deleted by us), `UD` (deleted by them) |
| `conflict-modes` | `git ls-files -u -- ':(literal)<file>'` | Mode, blob, and stage per side; `120000` = symlink, `160000` = submodule |
| `staged-empty` | `git diff --cached --quiet` | Exit 0 = nothing is staged |
| `picked-change` | `git show CHERRY_PICK_HEAD -- ':(literal)<file>'` | What the picked commit changes in one file |
| `binary-change` | `git show --numstat --format= CHERRY_PICK_HEAD -- ':(literal)<file>'` | A line starting `-<tab>-` = the picked commit changes a binary file |
| `stage-file` | `git add -- ':(literal)<file>'` | Write: mark a merged file resolved |
| `remove-file` | `git rm -- ':(literal)<file>'` | Write: resolve a delete/modify conflict by deleting the file |
| `continue` | `git -c merge.directoryRenames=false -c core.commentChar='^' -c core.editor=true -c commit.gpgsign=true cherry-pick --continue` | Write: commit the resolution, signed, message unchanged, then apply the next picked commit |
| `skip` | `git -c merge.directoryRenames=false -c core.commentChar='^' cherry-pick --skip` | Write: leave out the current picked commit, then apply the next one |
| `abort` | `git cherry-pick --abort` | Write: undo every pick of this run; the temporary branch is back at the target's tip |
| `new-commits` | `git rev-list --count --end-of-options 'refs/remotes/origin/<target>..HEAD'` | Number of commits on the temporary branch |
| `signatures` | `git log --format='%h %G? %s' --end-of-options 'refs/remotes/origin/<target>..HEAD'` | `%G?` per commit on the temporary branch |
| `head-short` | `git rev-parse --short HEAD` | Short sha of a detached starting point |

## Sensitive names

Never read a conflicted file with one of these names: `.env*`, `*.env`, `*.pem*`, `*.key*`, `*.p12`, `*.pfx`, `id_*`, `id_rsa*`, `id_ed25519*`, `id_ecdsa*`, `id_dsa*`, `*.ppk`, `*.kdbx`, `*.keychain*`, `.dockercfg`, `.dockerconfigjson`, `*.pkcs12`, `service-account*.json`, `*.keystore`, `.netrc`, `.npmrc`, `*credentials*`, `.envrc`, `.git-credentials`, `.pgpass`, `.pypirc`, `.htpasswd`, `*.p8`, `*.jks`, `*.gpg`, `*.tfstate*`, `*.tfvars*`, `*secret*`, `*password*`, `*passwd*`, `*kubeconfig*`, `.docker/config.json`, `.kube/config`, `.aws/config`, `*.asc`, `auth.json`, `.vault-token`, `.s3cfg`, `.boto`, `.my.cnf`, `_netrc`, `*.pk8`, `.vault_pass`, `*.token`, `.yarnrc.yml`, `.yarnrc`, `pip.conf`, `.config/gh/hosts.yml`, `.terraformrc`, `terraform.rc`, `gradle.properties`, `.git/config`, `*.ovpn`, `.bash_history`, `.zsh_history`, `.psql_history`, `.mysql_history`, `.python_history`, `.node_repl_history`, `client_secret*.json`, `serviceAccountKey.json`, `firebase-adminsdk-*.json`, `env.*`, `local.settings.json`, `.dev.vars`, `wp-config.php`, `appsettings.*.json`, `known_hosts`, `.ssh/*`, and anything under `.secrets/`.

Patterns match the base name and any path segment, ignoring case; a multi-segment entry matches by trailing path suffix. A name with a trailing `.bak` or `.old` is also checked as its base name (`id_rsa.bak` as `id_rsa`). The list is best effort: a name not listed may still be sensitive.
