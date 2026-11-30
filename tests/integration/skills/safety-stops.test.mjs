import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const skillsDir = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..', 'skills');

const filesUnder = (dir) =>
  readdirSync(dir, { withFileTypes: true }).flatMap((entry) =>
    entry.isDirectory() ? filesUnder(join(dir, entry.name)) : [join(dir, entry.name)]
  );

const skillText = (name) =>
  filesUnder(join(skillsDir, name))
    .filter((file) => file.endsWith('.md') && !file.endsWith(join('references', 'evals.md')))
    .map((file) => readFileSync(file, 'utf8'))
    .join('\n');

// Each entry is a fact stop that refuses without asking, or a write-scope limit; `--yes` never skips it. The audit-code-security entries pin step 1b's stop and step 5a.1's `--yes` default.
const STOPS = {
  'audit-code-security': [
    /Stopped: 1: run directory not ignored by git/,
    /1b\. Safety stop:.*never `--yes`-skipped/,
    /5a\.1\. Ask once, showing .*`Fix now`.*`--yes` takes `Report only`/
  ],
  'merge-github-pull-request': [
    /draft/i,
    /conflict/i,
    /head.*(changed|moved)/i,
    /Bypass eligibility/,
    /--match-head-commit|expectedHeadSha/
  ],
  'merge-gitlab-merge-request': [/draft/i, /conflict/i, /head.*(changed|moved)/i, /Bypass eligibility/],
  'rebase-onto': [/--force-with-lease=<branch>:<[^>]+>/, /--force-if-includes/, /Stopped: 1: protected branch/],
  'create-github-issue': [/Stopped: 3: duplicate #<n> not owned/],
  'create-gitlab-issue': [/Stopped: 3: duplicate #<iid> is not yours/],
  'setup-husky': [/foreign|another tool/i, /core\.hooksPath/],
  'push-commits': [/unsigned/i],
  'upgrade-dependencies': [/dirty|uncommitted/i],
  'build-skill': [
    /cdk:audit-skill/,
    /^- Never delete unless .*\(`Result: stopped`, `Stopped: <step>: delete without git`\).*`--yes` never skips this stop/m
  ],
  'audit-skill': [
    /^- non-goals: every path outside the target, any edit to a `scripts\/` executable/m,
    /^- Every fix to a target skill .*any edit to a `scripts\/` executable is out of scope/m
  ]
};

describe('safety stops are kept', () => {
  for (const [name, patterns] of Object.entries(STOPS)) {
    for (const pattern of patterns) {
      test(`${name} keeps ${pattern}`, () => {
        // Arrange
        const text = skillText(name);
        // Act
        const found = pattern.test(text);
        // Assert
        assert.ok(found, `${name} lost its stop: ${pattern}`);
      });
    }
  }

  for (const name of ['audit-skill', 'audit-subagent', 'build-skill', 'build-subagent']) {
    test(`${name} has no --owned flag and no dirty tracked file stop`, () => {
      // Arrange
      const text = skillText(name);
      // Act
      const found = /--owned|dirty tracked file/.test(text);
      // Assert
      assert.equal(found, false);
    });
  }

  describe('delete-branches force delete', () => {
    const dir = join(skillsDir, 'delete-branches');
    const skill = readFileSync(join(dir, 'SKILL.md'), 'utf8');
    const commands = readFileSync(join(dir, 'references', 'commands.md'), 'utf8');

    test('branch -D appears only in the delete-local-force row', () => {
      // Arrange
      const rows = commands.split('\n').filter((line) => /branch -D/.test(line));
      // Act
      const names = rows.map((line) => line.split('|')[1].trim());
      // Assert
      assert.deepEqual(names, ['`delete-local-force`']);
    });

    test('no delete-branches script contains a -D token', () => {
      // Arrange
      const scripts = filesUnder(join(dir, 'scripts')).filter((file) => file.endsWith('.mjs'));
      // Act
      const offenders = scripts.filter((file) => /(^|['"\s])-D(['"\s]|$)/.test(readFileSync(file, 'utf8')));
      // Assert
      assert.deepEqual(offenders, []);
    });

    test('step 8 asks Force delete or Keep before forcing', () => {
      // Arrange
      const step = skill.split('\n').find((line) => line.startsWith('8. **Delete local.**'));
      // Act
      const asks = /\*\*Force delete\*\* · \*\*Keep \(Recommended\)\*\*/.test(step);
      // Assert
      assert.equal(asks, true);
    });

    test('--yes is stated as never force-deleting', () => {
      // Arrange
      const pattern = /never force-deletes/;
      // Act
      const stated = pattern.test(skill);
      // Assert
      assert.equal(stated, true);
    });

    test('remote --force, --mirror, --no-verify and bare -f stay forbidden', () => {
      // Arrange
      const pattern = /Never remote `--force`/;
      // Act
      const forbidden = pattern.test(skill);
      // Assert
      assert.equal(forbidden, true);
    });

    test('branch -D stays out of allowed-tools', () => {
      // Arrange
      const frontmatter = skill.split('\n---')[0];
      // Act
      const allowed = /branch -D/.test(frontmatter);
      // Assert
      assert.equal(allowed, false);
    });
  });
});
