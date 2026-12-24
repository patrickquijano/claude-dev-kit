# Practices

Candidates for the two practice questions (security, code quality) in step 7. Re-check each against the runtime sources before offering it; one that no source supports is dropped, and an unreachable source is marked "unverified".

## Contents

- Sources · Security candidates · Code-quality candidates · Scoring

## Sources

- Hooks reference, security section: <https://code.claude.com/docs/en/hooks>
- Python subprocess security considerations: <https://docs.python.org/3/library/subprocess.html#security-considerations>
- OWASP Input Validation: <https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html>
- OWASP OS Command Injection Defense: <https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html>
- OWASP Error Handling: <https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html>
- OWASP Logging: <https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html>
- Python `__main__`: <https://docs.python.org/3/library/__main__.html>

## Security candidates

| ID | Practice | Source |
| --- | --- | --- |
| S1 | Treat all stdin fields as untrusted; check type before use | Hooks reference; OWASP Input |
| S2 | Spawn with an argument list, never `shell=True`, never interpolate input | OWASP OS Command Injection; Python subprocess |
| S3 | Set an explicit timeout on every child process | Python subprocess docs |
| S4 | Resolve file paths and keep them inside the project or plugin dir | Hooks reference (path traversal) |
| S5 | Quote or avoid shell variables; prefer exec form with `args` | Hooks reference |
| S6 | Never print secrets or env values; cap output length | OWASP Logging |
| S7 | Block only when the event allows it; otherwise warn | Hooks reference (exit codes) |

## Code-quality candidates

| ID  | Practice                                                                | Source                          |
| --- | ----------------------------------------------------------------------- | ------------------------------- |
| Q1  | One error boundary: one capped stderr line, exit 1                      | OWASP Error Handling            |
| Q2  | Side effects passed in as `deps` so the script is unit-testable         | Python subprocess docs          |
| Q3  | `__main__` guard so an import never runs the script                     | Python `__main__` docs          |
| Q4  | One merged JSON object on stdout, nothing else                          | Hooks reference (output)        |
| Q5  | Steps run in order, stop at the first failure, name the step            | Hooks reference (parallel runs) |
| Q6  | Pure helpers (`parse_input`, `require_field`) kept free of side effects | OWASP Input                     |

## Scoring

Score each option 0–10 on four criteria: fit to the need 40, supported by a runtime source 25, enforced rather than advisory 20, added complexity 15 (higher = simpler). Total = Σ weight × score / 10, range 0–100. Show the table and the strongest con of the Recommended option before each question.
