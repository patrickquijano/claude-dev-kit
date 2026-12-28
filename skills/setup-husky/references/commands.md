# Commands

A target or asset path holding `'` or a newline runs no command: stop (`Result: stopped`, `Stopped: <step>: unsafe path`) with the path named under `Open:`.

| Name | Command | Purpose |
| --- | --- | --- |
| `git-root` | `git rev-parse --show-toplevel` | Fails outside a git repo (preloaded in Context) |
| `python-version` | `python3 --version` | Python 3.12+ present (the hook and skill scripts need it) |
| `node-version` | `node --version` | Fails when Node.js is missing (preloaded in Context) |
| `gpgsign` | `git config --get commit.gpgsign` | Must be `true` |
| `signingkey` | `git config --get user.signingkey` | Must be set |
| `allowed-signers` | `git config --get gpg.ssh.allowedSignersFile` | Needed for SSH signing |
| `gpg-format` | `git config --get gpg.format` | `ssh` needs `allowed-signers` |
| `hooks-path` | `git config --get core.hooksPath` | Current hooks directory |
| `pm-check` | `command -v <pm>` | Fails when the package manager is missing |
| `add-dev` | `<pm> add -D <dependency> …` | Add dev dependencies; give no version, so the manager takes the latest stable; add `-w` (pnpm) or `-W` (yarn 1) at a workspace root, per `package-manager.md`; `npm install -D`, `bun add -d` for npm, bun |
| `husky-init` | `<exec> husky init` | Initialize Husky |
| `run-prepare` | `<pm> run prepare` | Install hooks, set `core.hooksPath` |
| `make-dir` | `mkdir -p '<target dir>'` | Before `copy-asset` when the target's folder is missing (`.claude/rules/` may not exist) |
| `copy-asset` | `cp '<asset file>' '<target file>'` | Copy a bundled file byte for byte, only when the target is absent |
| `chmod-exec` | `chmod +x <path>` | Make copied stubs executable |
| `merge-prepare` | `python3 ${CLAUDE_SKILL_DIR}/scripts/merge_prepare.py --pkg '<pkg>' (--existing-file '<absolute snapshot file inside the temp dir>' \| --package-json '<absolute package.json path>')` | JSON `{prepare, action}`: merged `scripts.prepare`; the existing script is read from a file, never passed as a shell argument; the snapshot file must be inside the temp directory (session scratchpad), otherwise the script exits 2 |
| `smoke-commit-msg` | `python3 <pkg>/.husky/commit_msg.py <file>` | Check the commit-msg hook |
