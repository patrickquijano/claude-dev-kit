import re

from support import ROOT

SITE = re.compile(r"[Ss]pawn[^\n]*?`cdk:([a-z-]+)`")
TOKENS = [
    re.compile(r"\b(?:kind|mode)\s+`([^`]+)`"),
    re.compile(r"`(?:kind|mode): ([a-z][a-z-]*)`"),
    re.compile(r"`mode=([a-z][a-z-]*)"),
]
POINTER = re.compile(r"brief[^.\n]*`[^`]*\.md`|\(Spawn briefs|same shape", re.IGNORECASE)
NEAR = 12
REGION = 14

# Keywords a brief must carry per kind, from each kind's "Required inputs" under `## Kinds` or `## Modes`.
AREA = [re.compile(r"\bdiff\b"), re.compile(r"\bhead\b"), re.compile(r"\bconventions\b"), re.compile(r"\bbatch\b")]


def patterns(*sources):
    return [re.compile(s) for s in sources]


REQUIRED_INPUTS = {
    "change-verifier": {
        "checks": patterns(r"\broot\b", r"\bchanged\b", r"documented commands|instruction summary"),
        "goals": patterns(r"\broot\b", r"goals", r"\bchanged\b"),
    },
    "code-reviewer": {
        "intent": [*AREA, *patterns(r"description", r"issues")],
        "correctness": AREA,
        "security": AREA,
        "quality": AREA,
        "sweep": [*AREA, *patterns(r"findings")],
        "threads": patterns(r"threads? file|threads\.md", r"thread ids?", r"\bhead\b", r"state definitions|## states"),
    },
    "codebase-explorer": {
        "locate": patterns(r"\broot\b", r"requirement|target"),
        "leftovers": patterns(r"\broot\b", r"\bchanged\b", r"identifiers"),
        "hypothesis": patterns(r"\broot\b", r"symptom", r"hypothesis", r"suspect"),
        "facts": patterns(r"\broot\b", r"facts"),
        "triage": patterns(r"\broot\b", r"finding id", r"scanner evidence"),
    },
    "practices-reviewer": {
        "dockerfile": patterns(r"dockerfile", r"\.dockerignore", r"build context"),
        "compose": patterns(r"compose", r"target"),
    },
    "repo-analyzer": {
        "devcontainer": patterns(r"\broot\b"),
        "gitignore": patterns(r"\broot\b", r"signals"),
        "readme": patterns(r"\broot\b"),
        "instructions": patterns(r"\broot\b"),
    },
    "rubric-scorer": {
        "skill-checklist": patterns(r"rubric", r"target", r"report"),
        "subagent-checklist": patterns(r"rubric", r"target", r"report"),
        "readme": patterns(r"readme", r"rubric", r"archetype", r"facts", r"omitted"),
        "project-instructions": patterns(r"rubric", r"principles", r"file paths", r"facts", r"omitted"),
    },
    "security-reviewer": {
        "recon": patterns(r"\broot\b", r"scope\.json"),
        "hunt": patterns(r"\broot\b", r"ledger unit"),
        "verify": patterns(r"\broot\b", r"candidate"),
    },
    "version-resolver": {
        "dependencies": patterns(r"project path", r"package manager", r"managers\.md"),
        "images": patterns(r"procedure|practices", r"images"),
        "packages": patterns(r"\broot\b", r"packages"),
    },
    "format-lint-analyzer": {"detect": patterns(r"\broot\b"), "check": patterns(r"\broot\b", r"tools")},
    "change-analyzer": {
        "branch-name": patterns(r"\broot\b", r"mode=branch-name", r"base="),
        "group": patterns(r"\broot\b", r"mode=group"),
    },
}


def read(path):
    return path.read_text(encoding="utf-8")


def walk(directory):
    out = []
    for entry in sorted(directory.iterdir(), key=lambda e: e.name):
        if entry.is_dir():
            out.extend(walk(entry))
        elif entry.name.endswith(".md") and entry.name != "evals.md":
            out.append(entry)
    return out


def load_agents():
    """An agent declares kinds (or modes) in Task step 1: "`kind` (`a`, `b`, or `c`)"."""
    agents = {}
    for file in sorted(f.name for f in (ROOT / "agents").iterdir() if f.name.endswith(".md")):
        text = read(ROOT / "agents" / file)
        m = re.search(r"^1\. .*?`(?:kind|mode)` \(([^)]*)\)", text, re.MULTILINE)
        if not m:
            continue
        kinds = re.findall(r"`([a-z][a-z-]*)`", m.group(1))
        section_match = re.search(r"^## (?:Kinds|Modes)\n([\s\S]*?)(?=^## )", text, re.MULTILINE)
        section = section_match.group(1) if section_match else ""
        headings = [h.strip() for h in re.findall(r"^### (.+)$", section, re.MULTILINE)]
        agents[file.removesuffix(".md")] = {"kinds": kinds, "headings": headings, "section": section}
    return agents


def parse_skills(agents):
    """Spawn sites and kind tokens of every skill markdown file (evals.md excluded)."""
    sites = []
    tokens = []
    for file in walk(ROOT / "skills"):
        rel = file.relative_to(ROOT).as_posix()
        skill = rel.split("/")[1]
        lines = read(file).split("\n")
        for i, line in enumerate(lines):
            for m in SITE.finditer(line):
                sites.append({"rel": rel, "skill": skill, "line": i + 1, "agent": m.group(1)})
        brief_file = any(re.search(r"^#+ .*brief", ln, re.IGNORECASE) for ln in lines)
        file_sites = [s for s in sites if s["rel"] == rel]
        for i, line in enumerate(lines):
            for form, regex in enumerate(TOKENS):
                for m in regex.finditer(line):
                    values = [re.sub(r"^<|>\Z", "", v.strip()) for v in re.split(r"[|,]|\bor\b", m.group(1))]
                    candidates = [s for s in file_sites if s["line"] <= i + 1 and i + 1 - s["line"] <= NEAR]
                    near = candidates[-1] if candidates else None
                    # Prose such as "kind `x`" counts only beside a spawn site; the backticked forms also count in a
                    # file with a brief heading.
                    if form == 0 and not near:
                        continue
                    if not near and not brief_file:
                        continue
                    tokens.append(
                        {
                            "rel": rel,
                            "skill": skill,
                            "line": i + 1,
                            "values": values,
                            "near": near,
                            "pointer": POINTER.search(line) is not None,
                        }
                    )
    return sites, tokens


AGENTS = load_agents()
SITES, TOKEN_LIST = parse_skills(AGENTS)


def skill_agents(skill):
    return list(dict.fromkeys(s["agent"] for s in SITES if s["skill"] == skill and s["agent"] in AGENTS))


def resolve(token):
    """The agent a token briefs: the nearest preceding spawn site, else the skill's kinded agents."""
    if token["near"] and token["near"]["agent"] in AGENTS:
        return [token["near"]["agent"]]
    return skill_agents(token["skill"])


def region_of(token):
    """Text of the brief after a token: up to REGION lines, stopping at a heading, another site, or another token."""
    lines = read(ROOT / token["rel"]).split("\n")
    out = [lines[token["line"] - 1]]
    for line in lines[token["line"] : token["line"] + REGION]:
        if line.startswith("#") or SITE.search(line) or any(regex.search(line) for regex in TOKENS):
            break
        out.append(line)
    base = "\n".join(out)
    text = base
    for ref in re.finditer(r"`## ([^`]+)`", base):
        heading = f"## {ref.group(1)}"
        at = next((idx for idx, ln in enumerate(lines) if ln == heading), -1)
        if at >= 0:
            text += "\n" + "\n".join(lines[at + 1 : at + 1 + REGION])
    return text.lower()


class TestAgentBriefsInSkillsMatchEachAgentDeclaredInputs:
    def test_the_parser_finds_spawns_and_kind_tokens_for_every_agent_that_declares_kinds(self):
        # Arrange
        kinded = list(AGENTS)
        # Act
        missing = [
            a for a in kinded if not any(s["agent"] == a for s in SITES) or not any(a in resolve(t) for t in TOKEN_LIST)
        ]
        # Assert
        assert len(kinded) >= 9, f"only {len(kinded)} agents declare kinds"
        assert missing == []

    def test_each_agent_kind_section_has_a_table_entry_here_and_a_required_inputs_line(self):
        # Arrange
        problems = []
        # Act
        for name, info in AGENTS.items():
            table = REQUIRED_INPUTS.get(name, {})
            for h in info["headings"]:
                if h not in table:
                    problems.append(f"{name}: no keyword entry for kind {h}")
                if h not in info["kinds"]:
                    problems.append(f"{name}: kind {h} not in Task step 1")
            for k in table:
                if k not in info["kinds"]:
                    problems.append(f"{name}: table kind {k} not declared")
            if len(info["headings"]) > 0 and not re.search(r"Required inputs", info["section"]):
                problems.append(f"{name}: no Required inputs")
        # Assert
        assert problems == []

    def test_every_kind_named_in_a_skill_is_declared_by_the_agent_it_briefs(self):
        # Arrange
        bad = []
        # Act
        for t in TOKEN_LIST:
            owners = resolve(t)
            for v in t["values"]:
                if v == "kind" or len(owners) == 0:
                    continue
                if not any(v in AGENTS[a]["kinds"] for a in owners):
                    bad.append(f"{t['rel']}:{t['line']} {'|'.join(owners)} kind {v}")
        # Assert
        assert bad == []

    def test_every_brief_supplies_the_required_inputs_of_its_kind(self):
        # Arrange
        bad = []
        checked = 0
        # Act
        for t in TOKEN_LIST:
            if t["pointer"]:
                continue
            owners = resolve(t)
            agent = owners[0] if owners else None
            table = REQUIRED_INPUTS.get(agent)
            if table is None:
                continue
            text = region_of(t)
            for v in t["values"]:
                required = table.get(v)
                if required is None and v == "kind" and agent == "code-reviewer":
                    required = AREA
                if required is None:
                    continue
                checked += 1
                absent = [regex.pattern for regex in required if not regex.search(text)]
                if len(absent) > 0:
                    bad.append(f"{t['rel']}:{t['line']} {agent} kind {v} lacks {', '.join(absent)}")
        # Assert
        assert checked > 0, "no brief was checked"
        assert bad == []
