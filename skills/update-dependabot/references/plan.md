# Plan

Detail for the printed summary at the end of step 5 of `SKILL.md`.

## Printed summary

Print it once, then write with no wait. It holds the target path, the diff against the existing file (or the whole new file), each stale or invalid key fixed and why, the research URLs, and, when `uvx` or `pipx` will run the schema check (`uvx-check`, `pipx-check`), that it may download `check-jsonschema`.

- Each fix round (step 7): print the failing checks, the cause, and the fix per file, then apply them.
