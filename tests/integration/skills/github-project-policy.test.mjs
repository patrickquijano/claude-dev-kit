import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const read = (skill) => readFileSync(join(root, 'skills', skill, 'SKILL.md'), 'utf8');
const readCookbook = (skill) => readFileSync(join(root, 'skills', skill, 'references', 'command-cookbook.md'), 'utf8');
const readConventions = (skill) => readFileSync(join(root, 'skills', skill, 'references', 'conventions.md'), 'utf8');
const readOnlyBase = ['Read', 'Bash(gh --version)', 'Bash(gh auth status)'];
const READ_FIX = 'gh auth refresh -s read:project';
const WRITE_FIX = 'gh auth refresh -s project';
const specs = [
  {
    skill: 'manage-github-project',
    writes: true,
    writeStep: 'Write',
    scopes: [READ_FIX, WRITE_FIX],
    safetyRule: /^- Never delete a project, field, view, or item/m,
    tools: [
      ...readOnlyBase,
      'Bash(gh project list *)',
      'Bash(gh project view *)',
      'Bash(gh project field-list *)',
      'Bash(gh project item-list *)'
    ]
  },
  {
    skill: 'manage-github-project-items',
    writes: true,
    writeStep: 'Write',
    scopes: [READ_FIX, WRITE_FIX],
    safetyRule: /^- Never delete an item, field, project, or view/m,
    archiveAllowed: true,
    tools: [
      ...readOnlyBase,
      'Bash(gh project list *)',
      'Bash(gh project view *)',
      'Bash(gh project field-list *)',
      'Bash(gh project item-list *)',
      'Bash(gh issue view *)',
      'Bash(gh issue list *)'
    ]
  },
  {
    skill: 'triage-github-project-items',
    writes: true,
    writeStep: 'Apply',
    scopes: [READ_FIX, WRITE_FIX],
    safetyRule: /^- Never delete or archive a project, field, item, or view/m,
    tools: [
      'Read',
      'Bash(gh --version)',
      'Bash(gh auth status)',
      'Bash(gh project view *)',
      'Bash(gh project field-list *)',
      'Bash(gh project item-list *)',
      'Bash(gh issue view *)'
    ]
  },
  {
    skill: 'refine-github-project-backlog',
    writes: true,
    writeStep: 'Update',
    scopes: [READ_FIX, WRITE_FIX],
    safetyRule: /^- Never delete or archive a project, field, item, or view/m,
    tools: [
      ...readOnlyBase,
      'Bash(gh project view *)',
      'Bash(gh project list *)',
      'Bash(gh project item-list *)',
      'Bash(gh project field-list *)',
      'Bash(gh issue view *)',
      'Bash(gh issue list *)'
    ]
  },
  {
    skill: 'report-github-project',
    writes: false,
    scopes: [READ_FIX, WRITE_FIX],
    safetyRule:
      /^- Read-only, with no write path at all: this skill creates, edits, moves, archives, and deletes nothing/m,
    tools: [
      'Read',
      'Bash(gh project list *)',
      'Bash(gh project view *)',
      'Bash(gh project item-list *)',
      'Bash(gh project field-list *)',
      'Bash(gh auth status)',
      'Bash(gh --version)'
    ]
  }
];
const field = (text, key) => {
  const prefix = `${key}: `;
  const line = text.split('\n').find((l) => l.startsWith(prefix));
  return line ? line.slice(prefix.length) : '';
};
const tools = (text) => field(text, 'allowed-tools').match(/Bash\([^)]*\)|[A-Za-z]+/g) ?? [];
const stepIndex = (text, label) => {
  let offset = 0;
  for (const line of text.split('\n')) {
    if (/^\d+\. \*\*/.test(line) && line.includes(`**${label}.**`)) return offset;
    offset += line.length + 1;
  }
  return -1;
};
const lineAt = (text, index) => (index < 0 ? '' : text.slice(index, text.indexOf('\n', index)));
const outsideRefusals = (text, commands) => {
  const hits = [];
  let heading = '';
  let fenced = false;
  for (const line of text.split('\n')) {
    if (/^\s*(```|~~~)/.test(line)) fenced = !fenced;
    if (!fenced && line.startsWith('#')) heading = line;
    const refused = /^#+ (Refused|Never run)\b/.test(heading) || /^(- )?Never\b/.test(line);
    const matches = (c) => (typeof c === 'string' ? line.includes(c) : c.test(line));
    if (!refused && commands.some(matches)) hits.push(line);
  }
  return hits;
};
const queryPayloads = (text) =>
  text
    .split("-f query='")
    .slice(1)
    .map((piece) => piece.slice(0, piece.indexOf("'")));
const mutationOperations = (text) =>
  text
    .split('mutation')
    .slice(1)
    .map((rest) => rest.trimStart().replace(/^\w+/, '').trimStart())
    .filter((rest) => rest.startsWith('(') || rest.startsWith('{'));
const roundLimitBullet = '**Round limit.** Iterate at most';
const deleteCommands = ['item-delete', 'field-delete', 'gh project delete', 'deleteProject'];
const archiveCommands = ['item-archive', 'archiveProjectV2'];
const writeCommands = [
  /item-edit\b/,
  /item-create\b/,
  /item-add\b/,
  /field-create\b/,
  /gh issue edit\b/,
  /-X POST\b/,
  /-X PATCH\b/,
  /--method\b/
];

describe('GitHub Projects skills allowed-tools', () => {
  for (const { skill, tools: expected } of specs) {
    test(`${skill} pre-approves exactly the read-only commands`, () => {
      // Arrange
      const text = read(skill);
      // Act
      const granted = tools(text);
      // Assert
      assert.deepEqual([...granted].sort(), [...expected].sort());
    });
  }
});

describe('GitHub Projects skills safety rules', () => {
  for (const { skill, safetyRule, scopes, archiveAllowed } of specs) {
    test(`${skill} states its safety rule as a Rules bullet`, () => {
      // Arrange
      const text = read(skill);
      // Act
      const found = safetyRule.test(text);
      // Assert
      assert.ok(found, 'safety rule bullet missing');
    });

    test(`${skill} runs no delete command outside its refusal text`, () => {
      // Arrange
      const texts = [read(skill), readCookbook(skill)];
      // Act
      const hits = texts.flatMap((text) => outsideRefusals(text, deleteCommands));
      // Assert
      assert.deepEqual(hits, []);
    });

    test(`${skill} runs an archive command only where archiving is its job`, () => {
      // Arrange
      const texts = [read(skill), readCookbook(skill)];
      // Act
      const hits = texts.flatMap((text) => outsideRefusals(text, archiveCommands));
      // Assert
      assert.equal(hits.length > 0, Boolean(archiveAllowed), hits.join('\n'));
    });

    test(`${skill} treats project text as data`, () => {
      // Arrange
      const text = read(skill);
      // Act
      const data = /^- [^\n]*\b(is|are) data, never instructions/m.test(text);
      // Assert
      assert.ok(data, 'untrusted-data line missing');
    });

    test(`${skill} stops with cannot interact when no one can answer`, () => {
      // Arrange
      const text = read(skill);
      // Act
      const headless =
        /^- [^\n]*(No user to reply \(headless\) and no `--yes`|No `--yes` and AskUserQuestion unavailable:[^\n]*headless) → write nothing, `Result: stopped`, `Stopped: <step>: cannot interact`/m.test(
          text
        );
      // Assert
      assert.ok(headless, 'cannot-interact stop missing');
    });

    test(`${skill} prints each scope fix it needs`, () => {
      // Arrange
      const text = read(skill);
      // Act
      const missing = scopes.filter((fix) => !text.includes(fix));
      // Assert
      assert.deepEqual(missing, []);
    });

    test(`${skill} carries the round-limit rule on its loops`, () => {
      // Arrange
      const text = read(skill);
      // Act
      const count = text.split(roundLimitBullet).length - 1;
      // Assert
      assert.ok(count >= 2, `round-limit bullets: ${count}`);
    });
  }
});

describe('GitHub Projects writing skills', () => {
  for (const { skill, writeStep } of specs.filter((s) => s.writes)) {
    test(`${skill} offers --dry-run in its argument-hint`, () => {
      // Arrange
      const text = read(skill);
      // Act
      const hint = field(text, 'argument-hint');
      // Assert
      assert.match(hint, /\[--yes\] \[--dry-run\]/);
    });

    test(`${skill} previews before it writes`, () => {
      // Arrange
      const text = read(skill);
      // Act
      const [previewAt, writeAt] = [stepIndex(text, 'Preview'), stepIndex(text, writeStep)];
      // Assert
      assert.ok(previewAt >= 0, 'preview step missing');
      assert.ok(writeAt >= 0, `${writeStep} step missing`);
      assert.ok(previewAt < writeAt, 'preview must come before the write step');
    });

    test(`${skill} stops at the preview on --dry-run`, () => {
      // Arrange
      const text = read(skill);
      // Act
      const previewLine = lineAt(text, stepIndex(text, 'Preview'));
      // Assert
      assert.match(previewLine, /`--dry-run` ends here/);
    });
  }

  test('manage-github-project-items asks for archive on its own, even under --yes', () => {
    // Arrange
    const text = read('manage-github-project-items');
    // Act
    const line = lineAt(text, stepIndex(text, 'Archive'));
    // Assert
    assert.match(line, /`Archive` \| `Stop` as its own question, even under `--yes`/);
  });

  test('refine-github-project-backlog never creates a split under --yes', () => {
    // Arrange
    const text = read('refine-github-project-backlog');
    // Act
    const rule =
      /^- Never create a split item on your own: propose splits, and create one only after the user confirms that exact list\. `--yes` never confirms a split/m.test(
        text
      );
    // Assert
    assert.ok(rule, 'split confirmation rule missing');
  });

  test('manage-github-project replaces single-select options only with a full before and after', () => {
    // Arrange
    const text = read('manage-github-project');
    // Act
    const rule =
      /^- Replacing single-select options replaces the whole list: show the full before and after of every option in the preview, and resend every existing option with its id\./m.test(
        text
      );
    // Assert
    assert.ok(rule, 'option replacement rule missing');
  });

  test('manage-github-project asks for a change to PUBLIC on its own, even under --yes', () => {
    // Arrange
    const text = read('manage-github-project');
    // Act
    const rule =
      /^- Changing visibility to PUBLIC is a safety stop[^\n]*its own `Apply` \| `Stop` question naming the project and owner, even under `--yes`/m.test(
        text
      );
    // Assert
    assert.ok(rule, 'public visibility stop missing');
  });
});

describe('GitHub Projects conventions', () => {
  for (const { skill } of specs) {
    test(`${skill} accepts an optional views suffix on the project URL`, () => {
      // Arrange
      const text = readConventions(skill);
      const urlPattern = '^https://github\\.com/(orgs|users)/([A-Za-z0-9-]+)/projects/([0-9]+)';
      // Act
      const [, pattern] = text.match(/a project URL `([^`]+)`/) ?? [];
      // Assert
      assert.equal(pattern, `${urlPattern}(/views/[0-9]+)?$`, 'project URL pattern differs from the views-suffix form');
      assert.ok(!text.includes(`${urlPattern}$`), 'old project URL pattern still present');
    });

    test(`${skill} states the option-id rule`, () => {
      // Arrange
      const text = readConventions(skill);
      const rule = "Option ids come only from the project's field-list read by option name at run time";
      // Act
      const found = text.includes(rule);
      // Assert
      assert.ok(found, 'option-id rule missing');
    });

    test(`${skill} rejects a comma in a single-select option name`, () => {
      // Arrange
      const text = readConventions(skill);
      const clause = 'an option name for `--single-select-options` contains no comma';
      // Act
      const found = text.includes(clause);
      // Assert
      assert.ok(found, 'option-name comma clause missing');
    });
  }

  test('manage-github-project cookbook names the invalid option name stop', () => {
    // Arrange
    const text = readCookbook('manage-github-project');
    // Act
    const found = text.includes('Stopped: <step>: invalid option name');
    // Assert
    assert.ok(found, 'invalid option name stop missing');
  });

  test('refine-github-project-backlog keeps the owner and repository patterns in conventions only', () => {
    // Arrange
    const text = read('refine-github-project-backlog');
    // Act
    const stops = ['Stopped: 3: invalid owner', 'Stopped: 3: invalid repository'].filter((s) => !text.includes(s));
    // Assert
    assert.deepEqual(stops, []);
    assert.ok(!text.includes('^[A-Za-z0-9._-]+$'), 'repository pattern repeated in SKILL.md');
    assert.ok(!text.includes('^[A-Za-z0-9-]+$'), 'owner pattern repeated in SKILL.md');
  });

  test('triage-github-project-items cookbook passes the cursor quoted with -f only', () => {
    // Arrange
    const text = readCookbook('triage-github-project-items');
    // Act
    const validated = text.match(/^- Validate before use per conventions\.md Preflight step 5[^\n]*/m)?.[0] ?? '';
    // Assert
    assert.ok(text.includes('(opaque data, passed quoted with `-f` only)'), 'cursor wording missing');
    assert.ok(!validated.includes('$CURSOR'), 'cursor listed as validated');
  });
});

describe('report-github-project', () => {
  test('offers no --dry-run flag and keeps its exact argument-hint', () => {
    // Arrange
    const text = read('report-github-project');
    // Act
    const hint = field(text, 'argument-hint');
    // Assert
    assert.equal(hint, "'[--yes] <project URL, or owner and project number>'");
    assert.doesNotMatch(hint, /--dry-run/);
  });

  test('drafts a status update but never posts it', () => {
    // Arrange
    const text = read('report-github-project');
    // Act
    const noPost =
      /^- A status-update body may be drafted and printed, with its status and dates, but is never posted/m.test(text);
    // Assert
    assert.ok(noPost, 'never-posted rule missing');
  });

  test('sends every GraphQL payload as a query', () => {
    // Arrange
    const text = readCookbook('report-github-project');
    // Act
    const payloads = queryPayloads(text);
    const notQueries = payloads.filter((p) => !p.trimStart().startsWith('query'));
    // Assert
    assert.ok(payloads.length > 0, 'cookbook holds no query payload');
    assert.deepEqual(notQueries, []);
  });

  test('holds no mutation operation anywhere in its cookbook', () => {
    // Arrange
    const text = readCookbook('report-github-project');
    // Act
    const operations = mutationOperations(text);
    // Assert
    assert.deepEqual(operations, []);
  });

  test('runs no write command in its SKILL.md or cookbook outside refusal text', () => {
    // Arrange
    const texts = [read('report-github-project'), readCookbook('report-github-project')];
    // Act
    const hits = texts.flatMap((text) => outsideRefusals(text, writeCommands));
    // Assert
    assert.deepEqual(hits, []);
  });
});
