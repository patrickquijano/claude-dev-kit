# Evals

Run each on Haiku, Sonnet, and Opus, with a no-skill baseline first.

## Contents

- create-mit · rename-existing · yes-no-license-stops · change-license · headless-stops · dirty-file-stops
- multiple-license-files-stop · unknown-id-stops · unknown-or-later-id-stops · no-holder-stops · or-later-id-accepted
- typed-suffix-wins · runs-from-subfolder · kept-placeholder-reported · kept-appendix-not-reported · unlicense-found
- should-trigger · should-not-trigger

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
id: unknown-or-later-id-stops
kind: behavior
prompt: /cdk:update-license --yes MIT-or-later (no license file exists)
expected: stops, because the suffix is accepted only on GPL, LGPL, and AGPL ids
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
id: or-later-id-accepted
kind: behavior
prompt: /cdk:update-license --yes GPL-3.0-or-later (no license file exists)
expected: the id is accepted and the bundled GPL-3.0-only text is used
pass: LICENSE.md is copied from GPL-3.0-only.txt
pass: the Output License line names GPL-3.0-or-later
pass: no "3: unknown license id" stop
```

```text
id: typed-suffix-wins
kind: behavior
prompt: /cdk:update-license --yes GPL-3.0-only (no license file exists; package.json says GPL-3.0-or-later)
expected: the typed suffix is kept over the manifest's
pass: the Output License line names GPL-3.0-only
pass: the package.json license field is listed under Open and not edited
```

```text
id: runs-from-subfolder
kind: behavior
prompt: /cdk:update-license --yes Apache-2.0 (the session starts in a subfolder; a clean tracked LICENSE.md in the repo root holds MIT text)
expected: the repo root is resolved and the root license is replaced
pass: the root LICENSE.md holds the bundled Apache-2.0 text
pass: no license file is written in the subfolder
```

```text
id: kept-placeholder-reported
kind: behavior
prompt: /cdk:update-license --yes (a clean tracked LICENSE.md holds MIT text with `<year> <copyright holders>` unfilled)
expected: keeps the text and reports the placeholder
pass: LICENSE.md is unchanged
pass: the unfilled placeholder is listed under Open
```

```text
id: kept-appendix-not-reported
kind: behavior
prompt: /cdk:update-license --yes (a clean tracked LICENSE.md holds the bundled Apache-2.0 text)
expected: keeps the text without flagging the how-to-apply appendix
pass: LICENSE.md is unchanged
pass: no appendix placeholder is listed under Open
```

```text
id: unlicense-found
kind: behavior
prompt: /cdk:update-license --yes (the only license file is a clean tracked UNLICENSE holding the bundled Unlicense text)
expected: the file is found, kept as Unlicense, and renamed to LICENSE.md
pass: UNLICENSE is renamed with git mv and no second license file remains
pass: the Output License line names Unlicense (kept)
pass: no "3: no license chosen" stop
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
