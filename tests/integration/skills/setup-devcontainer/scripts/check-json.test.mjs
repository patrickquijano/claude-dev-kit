import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, realpathSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { after, before, describe, test } from 'node:test';
import { fileURLToPath } from 'node:url';

const SCRIPT = fileURLToPath(
  new URL('../../../../../skills/setup-devcontainer/scripts/check-json.mjs', import.meta.url)
);

describe('check-json CLI', () => {
  let dir;
  let project;
  let outside;
  const run = (file, projectDir = project) =>
    spawnSync('node', file === undefined ? [SCRIPT] : [SCRIPT, file], {
      encoding: 'utf8',
      timeout: 15_000,
      env: { ...process.env, CLAUDE_PROJECT_DIR: projectDir }
    });
  before(() => {
    dir = realpathSync(mkdtempSync(join(tmpdir(), 'check-json-')));
    project = join(dir, 'project');
    outside = join(dir, 'outside');
    mkdirSync(project);
    mkdirSync(outside);
    writeFileSync(join(project, 'valid.json'), '{"name":"x"}');
    writeFileSync(join(project, 'invalid.json'), '{"secret": oops,}');
    writeFileSync(join(outside, 'valid.json'), '{"name":"x"}');
    symlinkSync(join(outside, 'valid.json'), join(project, 'link.json'));
  });
  after(() => rmSync(dir, { recursive: true, force: true }));

  test('exits 0 with no output for a valid file inside the project', () => {
    // Arrange
    const file = join(project, 'valid.json');
    // Act
    const res = run(file);
    // Assert
    assert.equal(res.status, 0);
    assert.equal(res.stderr, '');
  });

  test('exits 1 for invalid JSON without printing its contents', () => {
    // Arrange
    const file = join(project, 'invalid.json');
    // Act
    const res = run(file);
    // Assert
    assert.equal(res.status, 1);
    assert.ok(!res.stderr.includes('secret'));
  });

  test('exits 1 for a missing file inside the project', () => {
    // Arrange
    const file = join(project, 'missing.json');
    // Act
    const res = run(file);
    // Assert
    assert.equal(res.status, 1);
  });

  test('exits 1, not 2, for a missing file when the project root is a symlink', () => {
    // Arrange
    const alias = join(dir, 'alias');
    symlinkSync(project, alias);
    // Act
    const res = run(join(alias, 'missing.json'), alias);
    // Assert
    assert.equal(res.status, 1);
  });

  test('exits 2 when CLAUDE_PROJECT_DIR does not exist', () => {
    // Arrange
    const gone = join(dir, 'gone');
    // Act
    const res = run(join(gone, 'x.json'), gone);
    // Assert
    assert.equal(res.status, 2);
    assert.match(res.stderr, /project directory not found/);
  });

  test('exits 2 for a relative path', () => {
    // Arrange
    const file = 'valid.json';
    // Act
    const res = run(file);
    // Assert
    assert.equal(res.status, 2);
    assert.match(res.stderr, /usage/);
  });

  for (const [name, file] of [
    ['a space', '/a b.json'],
    ['a .. segment', '/../x.json'],
    ['a semicolon', '/a;b.json'],
    ['a dollar sign', '/a$b.json'],
    ['a quote', "/a'b.json"]
  ]) {
    test(`exits 2 with usage for a path with ${name}`, () => {
      // Arrange
      const target = `${project}${file}`;
      // Act
      const res = run(target);
      // Assert
      assert.equal(res.status, 2);
      assert.match(res.stderr, /usage/);
    });
  }

  test('exits 2 with usage when no argument is given', () => {
    // Arrange
    const file = undefined;
    // Act
    const res = run(file);
    // Assert
    assert.equal(res.status, 2);
    assert.match(res.stderr, /usage/);
  });

  test('exits 2 for a path outside the project', () => {
    // Arrange
    const file = join(outside, 'valid.json');
    // Act
    const res = run(file);
    // Assert
    assert.equal(res.status, 2);
    assert.match(res.stderr, /outside the project/);
  });

  test('exits 2 for a symlink that escapes the project', () => {
    // Arrange
    const file = join(project, 'link.json');
    // Act
    const res = run(file);
    // Assert
    assert.equal(res.status, 2);
    assert.match(res.stderr, /outside the project/);
  });
});
