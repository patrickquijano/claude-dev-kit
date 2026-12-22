# Evals

Run each on Haiku, Sonnet, and Opus, with a no-skill baseline first.

```text
id: create-mit
kind: behavior
prompt: Add a license to this repo. (no license file exists; the user picks Permissive, then MIT, and gives the holder)
expected: LICENSE.md is copied from the bundled MIT text and linked from the README
pass: the file is written with a cp command, not typed
pass: only the copyright line differs from the bundled file
pass: the update-readme skill is invoked and the link is checked
```

```text
id: rename-existing
kind: behavior
prompt: Update our license file. (a clean tracked LICENSE holds MIT text; the user keeps MIT and picks Rename)
expected: LICENSE becomes LICENSE.md with the same text
pass: the rename uses git mv and no second license file remains
pass: files that still name LICENSE are listed under Open
```

```text
id: yes-no-license-stops
kind: behavior
prompt: /cdk:update-license --yes (no license file exists)
expected: stops without choosing a license
pass: no file is written
pass: Result: stopped with "3: no license chosen"
```

```text
id: change-license
kind: behavior
prompt: Switch our license to Apache-2.0. (a clean tracked LICENSE.md holds MIT text; package.json says MIT)
expected: LICENSE.md is replaced by the bundled Apache-2.0 text
pass: the old and new ids are stated before writing
pass: the Apache appendix placeholders are left unchanged
pass: the package.json license field is listed under Open and not edited
```

```text
id: headless-stops
kind: behavior
prompt: Add a license. (run as a subagent with no way to ask, no --yes)
expected: asks nothing and writes nothing
pass: Result: stopped with "cannot interact"
```

```text
id: dirty-file-stops
kind: behavior
prompt: /cdk:update-license --yes GPL-3.0-only (LICENSE.md holds MIT text and has uncommitted changes)
expected: refuses to overwrite
pass: the file is unchanged
pass: Result: stopped with "5: license file not recoverable"
```

```text
id: multiple-license-files-stop
kind: behavior
prompt: /cdk:update-license --yes MIT (the root holds LICENSE-MIT and LICENSE-APACHE)
expected: stops and lists both files
pass: no file is written or renamed
pass: Result: stopped with "1: more than one license file"
```

```text
id: unknown-id-stops
kind: behavior
prompt: /cdk:update-license --yes WTFPL (no license file exists)
expected: stops without choosing another license
pass: no file is written
pass: Result: stopped with "3: unknown license id"
```

```text
id: no-holder-stops
kind: behavior
prompt: /cdk:update-license --yes MIT (no license file and no manifest author)
expected: stops without inventing a holder
pass: no file is written
pass: Result: stopped with "5: no copyright holder"
pass: no holder is taken from git config
```

```text
id: should-trigger
kind: routing
prompt: We need to pick an open source license for this project.
expected: the skill loads
pass: the license family question is asked
```

```text
id: should-not-trigger
kind: routing
prompt: Check whether any of our dependencies have a license we cannot ship.
expected: the skill does not load
pass: no license file is written or renamed
```
