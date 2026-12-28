import pytest
from support import ROOT, eval_case

COMPOSE = "skills/build-docker-compose"
SWARM = "skills/build-docker-swarm-compose"
DOCKERFILE = "skills/build-dockerfile"
DEVCONTAINER = "skills/setup-devcontainer"

RULE_PINS = {
    "compose-no-goals-question": (
        f"{COMPOSE}/references/grill.md",
        (
            "- No stated goals → take the criteria from the request and `practices.md`; "
            "never ask a separate goals question."
        ),
    ),
    "compose-no-signal-no-recommended": (
        f"{COMPOSE}/references/flow.md",
        (
            "no signal → mark no option Recommended, overriding `grill.md` `## Recommend`, "
            "and under `--yes` leave it unset."
        ),
    ),
    "compose-up-to-3-pool": (
        f"{COMPOSE}/references/services.md",
        (
            "Each question offers up to 3 candidates (fewer when a pool member is dropped), the top-scored ones, "
            "plus **None (not set up)**;"
        ),
    ),
    "compose-up-to-3-clarify": (
        f"{COMPOSE}/references/flow.md",
        (
            "Each offers up to 3 candidates (fewer when a pool member is dropped), the top-scored ones from the pool "
            "in `services.md`, plus **None (not set up)**;"
        ),
    ),
    "compose-reads-named-paths": (
        f"{COMPOSE}/references/flow.md",
        "Read no other path except those the input names (never `.env*` or secret files).",
    ),
    "compose-named-compose-file-is-create-target": (
        f"{COMPOSE}/references/flow.md",
        "a named compose file that does not exist is the create target, not a missing path.",
    ),
    "compose-analyze-named-paths": (
        f"{COMPOSE}/references/flow.md",
        "Collect only what the input, a path it names, or an existing compose file states:",
    ),
    "compose-sources-named-paths": (
        f"{COMPOSE}/SKILL.md",
        "- Sources: every key and value written comes from the input, a path it names, an existing compose file,",
    ),
    "devcontainer-splits-extension-questions": (
        f"{DEVCONTAINER}/references/flow.md",
        (
            "The extension IDs fill the questions Call 2 has left (AskUserQuestion takes at most 4 per call), "
            "2 to 4 options each (a lone ID is a yes/no question); IDs that do not fit are listed under `Open:`."
        ),
    ),
    "dockerfile-named-target": (
        f"{DOCKERFILE}/references/flow.md",
        (
            "Target file: the Dockerfile the input asks to write, update, or review, named by path or file name "
            "(`Dockerfile`, `Dockerfile.*`, or `*.Dockerfile`; a bare file name is in the app dir, a path starts "
            "at the working directory), else `<app dir>/Dockerfile`;"
        ),
    ),
    "dockerfile-example-and-candidates": (
        f"{DOCKERFILE}/references/flow.md",
        (
            "A Dockerfile named only as an example is read-only. Two or more candidates → ask which one "
            "(`--yes`: `Result: stopped`, `Stopped: 1: ambiguous target`)."
        ),
    ),
    "dockerfile-named-target-path-safety": (
        f"{DOCKERFILE}/references/flow.md",
        (
            "A named target must stay inside the repo root (no repo: the working directory), checked after "
            "resolving symlinks, and use only letters, digits, `.`, `_`, `-`, and `/`, with no `..` and no "
            "leading `-`;"
        ),
    ),
    "dockerfile-symlink-check-command": (
        f"{DOCKERFILE}/references/flow.md",
        (
            "For every target, the default included, run `real-path` on its single-quoted path "
            "(one holding `'` or a newline is unsafe) and apply the bound to what it prints."
        ),
    ),
    "dockerfile-missing-target-checks-ancestor": (
        f"{DOCKERFILE}/references/flow.md",
        (
            "A path `real-path` fails on does not exist only when `link-check` also reports no such file: "
            "then apply only the root and `.git/` bounds to its nearest existing ancestor."
        ),
    ),
    "dockerfile-gnu-dangling-link": (
        f"{DOCKERFILE}/references/flow.md",
        (
            "A target `link-check` shows as a link (`->`) to a missing file is dangling, "
            "even where `real-path` succeeds (GNU)."
        ),
    ),
    "dockerfile-resolved-name-and-place": (
        f"{DOCKERFILE}/references/flow.md",
        (
            "The resolved file name must also be `Dockerfile`, `Dockerfile.*`, or `*.Dockerfile`, "
            "and the resolved path outside `.git/`."
        ),
    ),
    "dockerfile-unresolvable-is-unsafe": (
        f"{DOCKERFILE}/references/flow.md",
        (
            "A symlink that resolves outside the root, an existing entry that cannot be resolved "
            "(a dangling symlink included), any other `real-path` failure, or a wrong resolved name or place "
            "is an unsafe path, handled as above."
        ),
    ),
    "dockerfile-real-path-row": (
        f"{DOCKERFILE}/references/commands.md",
        (
            "| `real-path` | `realpath '<Dockerfile or its directory>'` | "
            "Resolve symlinks before the target bound check |"
        ),
    ),
    "dockerfile-link-check-row": (
        f"{DOCKERFILE}/references/commands.md",
        ("| `link-check` | `ls -ld '<path>'` | Tell a dangling symlink (listed) from a missing path |"),
    ),
    "swarm-named-file-keeps-path": (
        "skills/build-docker-swarm-compose/references/flow.md",
        "A named stack file keeps that path, even against `## File names` (a `.yml` name is noted under `Open:`); else",
    ),
    "compose-analyze-step-named-paths": (
        f"{COMPOSE}/SKILL.md",
        "and volumes from the input, the paths it names, and compose files only (`flow.md` `## Analyze`).",
    ),
    "compose-named-file-keeps-path": (
        f"{COMPOSE}/references/flow.md",
        (
            "A named compose file keeps that path, even against `## File names` "
            "(a `.yml` name is noted under `Open:`), unless the user chose Rename for it (then `compose.yaml`); "
            "with no named file, name it"
        ),
    ),
    "dockerfile-mode-follows-target": (
        f"{DOCKERFILE}/references/flow.md",
        "the target file exists → update; else create.",
    ),
    "dockerfile-write-follows-target": (
        f"{DOCKERFILE}/SKILL.md",
        "only to the target Dockerfile (`flow.md` `## Pre-flight`) and `.dockerignore` at the context root",
    ),
    "dockerfile-output-follows-target": (
        f"{DOCKERFILE}/SKILL.md",
        "`Files:` prints the target file's path in place of `Dockerfile` when the input named another file.",
    ),
}

EVAL_PINS = [
    (COMPOSE, "asks-app", "pass: Asks Backend API | Frontend UI after a grill table, with no Recommended option"),
    (
        COMPOSE,
        "backend-multiselect-none",
        (
            "pass: Each offers up to 3 candidates (fewer when a pool member is dropped) from `services.md` "
            "plus None (not set up); choosing None adds no service"
        ),
    ),
    (
        SWARM,
        "latest-stable-pin",
        (
            "pass: When the lookup fails, the skill asks the user for the image tag; under `--yes` the image is left "
            "unset and listed under `Open:`"
        ),
    ),
    (
        DEVCONTAINER,
        "many-host-extensions",
        "pass: No extension question has more than 4 options, and no call has more than 4 questions",
    ),
    (DEVCONTAINER, "many-host-extensions", "pass: Each of the six IDs is offered or listed under `Open:`"),
    (
        DOCKERFILE,
        "example-dockerfile-is-read-only",
        "pass: Writes `<app dir>/Dockerfile`; `services/api/Dockerfile` is unchanged",
    ),
    (DOCKERFILE, "named-dockerfile-is-target", "pass: Reviews and lints `Dockerfile.prod`; never ends `nothing-to-do`"),
]

STALE_PINS = [
    (f"{COMPOSE}/references/grill.md", "No stated goals → ask for them first."),
    (f"{COMPOSE}/references/flow.md", "Read no other path."),
    (f"{DOCKERFILE}/references/flow.md", "Dockerfile exists in the app dir → update"),
    (f"{DOCKERFILE}/references/flow.md", "For a named target, run `real-path`"),
    (f"{COMPOSE}/references/flow.md", "(a `.yml` name is noted under `Open:`); else"),
]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


class TestDockerAuditFixes:
    def test_build_dockerfile_allows_realpath(self):
        # Arrange
        lines = read(f"{DOCKERFILE}/SKILL.md").splitlines()
        # Act
        found = any(line.startswith("allowed-tools: ") and "Bash(realpath *)" in line for line in lines)
        # Assert
        assert found, "allowed-tools lacks Bash(realpath *)"

    @pytest.mark.parametrize(("path", "sentence"), RULE_PINS.values(), ids=RULE_PINS.keys())
    def test_states_the_rule(self, path, sentence):
        # Arrange
        text = read(path)
        # Act
        found = sentence in text
        # Assert
        assert found, f"{path} lacks: {sentence}"

    @pytest.mark.parametrize(("skill", "case_id", "line"), EVAL_PINS)
    def test_eval_case_states_the_outcome(self, skill, case_id, line):
        # Arrange
        case = eval_case(skill, case_id)
        # Act
        found = line in case.splitlines()
        # Assert
        assert found, f"{skill} eval {case_id} lacks: {line}"

    @pytest.mark.parametrize(("path", "phrase"), STALE_PINS)
    def test_drops_the_contradicting_wording(self, path, phrase):
        # Arrange
        text = read(path)
        # Act
        found = phrase in text
        # Assert
        assert found is False, f"{path} still says: {phrase}"
