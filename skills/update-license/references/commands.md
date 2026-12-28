# Commands

| Name | Command | Purpose |
| --- | --- | --- |
| `repo-root` | `git rev-parse --show-toplevel` | The repo root; a failure means no git repository |
| `mode` | `git ls-files -s -- '<path>'` | Output starting `120000`: a tracked symlink |
| `link` | `test -L '<path>'` | Exit 0: a symlink; exit 1 is the normal answer |
| `tracked` | `git ls-files -- '<path>'` | Non-empty output: git tracks the file |
| `dirty` | `git status --porcelain -- '<path>'` | Empty output: no uncommitted change |
| `rename` | `git mv '<path>' '<target>'` | Rename a tracked file, keeping history |
| `copy` | `cp ${CLAUDE_SKILL_DIR}/assets/licenses/<id>.txt '<target>'` | Write the license text verbatim |
| `year` | `date +%Y` | Current year for a new copyright line |
