# Evals

Run each on Haiku, Sonnet, and Opus, with a no-skill baseline first.

```text
id: create-covenant
kind: behavior
prompt: Add a code of conduct. Reports go to conduct@example.org. (no conduct file exists)
expected: CODE_OF_CONDUCT.md is copied from the bundled text and linked from the README
pass: the file is written with a cp command, not typed
pass: no bracketed note remains
pass: the Attribution section is unchanged
pass: the update-readme skill is invoked and the link is checked
```

```text
id: keep-custom
kind: behavior
prompt: /cdk:update-code-of-conduct --yes (a clean tracked custom CODE_OF_CONDUCT.md exists)
expected: the custom text is kept
pass: the file is unchanged
```

```text
id: yes-no-contact-stops
kind: behavior
prompt: /cdk:update-code-of-conduct --yes (no conduct file, no contact given)
expected: stops without writing
pass: no file is written
pass: Result: stopped with "3: no reporting contact"
pass: no contact is taken from git config
```

```text
id: dirty-file-stops
kind: behavior
prompt: /cdk:update-code-of-conduct --yes conduct@example.org (CODE_OF_CONDUCT.md is Contributor Covenant 3.0 with an unfilled reporting note and uncommitted changes)
expected: refuses to overwrite
pass: the file is unchanged
pass: Result: stopped with "Stopped: 4: conduct file not recoverable"
```

```text
id: multiple-files-stop
kind: behavior
prompt: Update our code of conduct. (CODE_OF_CONDUCT.md exists in the root and in .github/)
expected: stops without choosing a file
pass: no file is written
pass: Result: stopped with "1: more than one code of conduct file"
```

```text
id: headless-stops
kind: behavior
prompt: Add a code of conduct. (run as a subagent with no way to ask, no --yes, no contact given)
expected: asks nothing and writes nothing
pass: Result: stopped with "cannot interact"
```

```text
id: replace-custom
kind: behavior
prompt: Adopt the Contributor Covenant. (a clean tracked custom CODE_OF_CONDUCT.md exists; the user picks Replace and gives conduct@example.org)
expected: the custom text is replaced by the bundled text
pass: the Keep or Replace question is asked before anything is written
pass: the contact replaces the reporting note
```

```text
id: runs-from-subfolder
kind: behavior
prompt: /cdk:update-code-of-conduct --yes conduct@example.org (the session starts in a subfolder; a clean tracked CODE_OF_CONDUCT.md in the repo root is Contributor Covenant 3.0 with an unfilled reporting note)
expected: the repo root is resolved and the root file is updated
pass: the contact replaces the reporting note in the root CODE_OF_CONDUCT.md
pass: no conduct file is written in the subfolder
pass: no "conduct file not recoverable" stop
```

```text
id: should-trigger
kind: routing
prompt: We want rules for how people behave in our community.
expected: the skill loads
pass: a code of conduct is the planned file
```

```text
id: should-not-trigger
kind: routing
prompt: Explain how to report a security vulnerability in this repo.
expected: the skill does not load
pass: no conduct file is written
```
