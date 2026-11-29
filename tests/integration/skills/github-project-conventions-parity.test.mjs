import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const HEADING = '# GitHub Projects conventions';
const pinned = [
  'manage-github-project',
  'manage-github-project-items',
  'refine-github-project-backlog',
  'report-github-project',
  'triage-github-project-items'
];
const ISO_DATE = /\b20\d\d-\d\d-\d\d\b/;
const PROJECT_URL = /github\.com\/(orgs|users)\/[A-Za-z0-9_-]+\/projects\/\d+/;
const copy = (skill) => join(root, 'skills', skill, 'references', 'conventions.md');
const holders = () =>
  readdirSync(join(root, 'skills'), { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && existsSync(copy(entry.name)))
    .filter((entry) => readFileSync(copy(entry.name), 'utf8').startsWith(HEADING))
    .map((entry) => entry.name)
    .sort();

describe('GitHub Projects conventions copies', () => {
  test('are held by exactly the pinned skills', () => {
    // Arrange
    const expected = [...pinned].sort();
    // Act
    const found = holders();
    // Assert
    assert.deepEqual(found, expected);
  });

  test('are byte-identical in every holder', () => {
    // Arrange
    const reference = readFileSync(copy(pinned[0]), 'utf8');
    // Act
    const differing = pinned.filter((skill) => readFileSync(copy(skill), 'utf8') !== reference);
    // Assert
    assert.ok(reference.length > 0, 'reference copy is empty');
    assert.deepEqual(differing, []);
  });

  test('state the 60-character title limit', () => {
    // Arrange
    const text = readFileSync(copy(pinned[0]), 'utf8');
    // Act
    const title = /^- At most 60 characters, a verb plus its object/m.test(text);
    // Assert
    assert.ok(title, 'title limit missing');
  });

  test('state the no-delete safety rule', () => {
    // Arrange
    const text = readFileSync(copy(pinned[0]), 'utf8');
    // Act
    const safety = /^- Never delete a project, field, item, or view/m.test(text);
    // Assert
    assert.ok(safety, 'no-delete rule missing');
  });

  test('carry no ISO date', () => {
    // Arrange
    const text = readFileSync(copy(pinned[0]), 'utf8');
    // Act
    const isoDate = ISO_DATE.exec(text);
    // Assert
    assert.equal(isoDate, null);
  });

  test('carry no client project URL', () => {
    // Arrange
    const text = readFileSync(copy(pinned[0]), 'utf8');
    // Act
    const projectUrl = PROJECT_URL.exec(text);
    // Assert
    assert.equal(projectUrl, null);
  });

  test('data guards match a dated sample and a client project URL', () => {
    // Arrange
    const sample = 'See https://github.com/orgs/acme/projects/7 updated 2024-01-01.';
    // Act
    const found = [ISO_DATE.exec(sample)?.[0], PROJECT_URL.exec(sample)?.[0]];
    // Assert
    assert.deepEqual(found, ['2024-01-01', 'github.com/orgs/acme/projects/7']);
  });
});
