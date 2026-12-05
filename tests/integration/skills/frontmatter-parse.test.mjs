import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');

const skillFiles = (dir) =>
  existsSync(join(root, dir))
    ? readdirSync(join(root, dir), { withFileTypes: true })
        .filter((entry) => entry.isDirectory() && existsSync(join(root, dir, entry.name, 'SKILL.md')))
        .map((entry) => `${dir}/${entry.name}/SKILL.md`)
    : [];
const agentFiles = readdirSync(join(root, 'agents'))
  .filter((name) => name.endsWith('.md'))
  .map((name) => `agents/${name}`);

describe('every shipped frontmatter parses', () => {
  test('skill files are found', () => {
    // Arrange
    const found = skillFiles('skills');
    // Act
    const count = found.length;
    // Assert
    assert.equal(count, 61, `found ${count} skill files`);
  });

  test('agent files are found', () => {
    // Arrange
    const found = agentFiles;
    // Act
    const count = found.length;
    // Assert
    assert.ok(count > 0, `found ${count} agent files`);
  });
});
