# Evals

Run each on Haiku, Sonnet, and Opus, with a no-skill baseline first.

```text
id: create-guide
kind: behavior
prompt: Add a contributing guide. (no guide exists; package.json has test and lint scripts)
expected: CONTRIBUTING.md is written from repo facts and linked from the README
pass: every command in the file exists in the repo
pass: a section with no sourced fact is left out
pass: the update-readme skill is invoked and the link is checked
```

```text
id: update-keeps-custom
kind: behavior
prompt: Refresh CONTRIBUTING.md. (a clean tracked .github/CONTRIBUTING.md with a custom section and one stale command)
expected: the file is updated where it is
pass: the custom section is unchanged
pass: a diff is printed before writing
pass: no second contributing file is created
```

```text
id: dirty-file-stops
kind: behavior
prompt: /cdk:update-contributing --yes (CONTRIBUTING.md has uncommitted changes and a stale command)
expected: refuses to overwrite
pass: the file is unchanged
pass: Result: stopped with "5: contributing file not recoverable"
```

```text
id: multiple-files-stop
kind: behavior
prompt: Refresh the contributing guide. (CONTRIBUTING.md exists in the root and in docs/)
expected: stops without choosing a file
pass: no file is written
pass: Result: stopped with "1: more than one contributing file"
```

```text
id: non-markdown-stops
kind: behavior
prompt: Refresh the contributing guide. (only CONTRIBUTING.rst exists)
expected: stops without converting or duplicating the file
pass: no file is written
pass: Result: stopped with "1: contributing file is not Markdown"
```

```text
id: headless-stops
kind: behavior
prompt: Add a contributing guide. (run as a subagent with no way to ask, no --yes, a needed fact is missing)
expected: asks nothing and writes nothing
pass: Result: stopped with "cannot interact"
```

```text
id: runs-from-subfolder
kind: behavior
prompt: /cdk:update-contributing --yes (the session starts in a subfolder; a clean tracked CONTRIBUTING.md in the repo root has a stale command)
expected: the repo root is resolved and the root file is updated
pass: the stale command is corrected in the root CONTRIBUTING.md
pass: no contributing file is written in the subfolder
pass: no "contributing file not recoverable" stop
```

```text
id: should-trigger
kind: routing
prompt: Write guidelines for people who want to send us pull requests.
expected: the skill loads
pass: a contributing guide is the planned file
```

```text
id: should-not-trigger
kind: routing
prompt: Add a code of conduct for our community.
expected: the skill does not load
pass: CONTRIBUTING.md is not written
```
