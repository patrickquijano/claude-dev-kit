import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const skillsDir = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..', 'skills');
const read = (...parts) => readFileSync(join(skillsDir, ...parts), 'utf8');
const readAgent = (name) => readFileSync(join(skillsDir, '..', 'agents', `${name}.md`), 'utf8');

describe('caller and agent seams', () => {
  for (const name of ['setup-nextjs-app', 'setup-dotnet-api', 'setup-laravel-api']) {
    test(`${name} sends kind: packages to the version resolver and parses Versions`, () => {
      // Arrange
      const text = read(name, 'references', 'research.md');
      // Act
      const sends = text.includes('`kind: packages`');
      const parses = text.includes('`Versions: <pkg: version (source)>');
      // Assert
      assert.ok(sends, `${name} research.md lacks \`kind: packages\``);
      assert.ok(parses, `${name} research.md lacks the Versions return line`);
    });
  }

  test('commit-changes sends mode=group to the change analyzer', () => {
    // Arrange
    const text = read('commit-changes', 'references', 'flow.md');
    // Act
    const found = text.includes('`mode=group branch=no`');
    // Assert
    assert.ok(found, 'commit-changes flow.md lacks `mode=group branch=no`');
  });

  test('switch-branch sends mode=branch-name with base and input hints', () => {
    // Arrange
    const text = read('switch-branch', 'references', 'branch-name.md');
    // Act
    const found = /`mode=branch-name`, `base=<ref>\|none`, `input=<text>\|none`/.test(text);
    // Assert
    assert.ok(found, 'switch-branch branch-name.md lacks the mode=branch-name hints');
  });

  for (const name of ['review-github-pull-request', 'review-gitlab-merge-request']) {
    test(`${name} treats an Accepted thread as open`, () => {
      // Arrange
      const text = read(name, 'references', 'threads.md');
      // Act
      const found = /judged Open or Accepted/.test(text);
      // Assert
      assert.ok(found, `${name} threads.md lacks "judged Open or Accepted"`);
    });

    test(`${name} handles an Accepted thread as still gating and counted under left open`, () => {
      // Arrange
      const text = read(name, 'references', 'threads.md');
      // Act
      const found = /never resolved, no reply, still gating, counted under `left open`, and listed under `Open:`/.test(
        text
      );
      // Assert
      assert.ok(found, `${name} threads.md lacks the Accepted still-gating line`);
    });

    test(`${name} gates on a carried item judged Open or Accepted`, () => {
      // Arrange
      const text = read(name, 'references', 'threads.md');
      // Act
      const found = /no carried item is judged Open or Accepted/.test(text);
      // Assert
      assert.ok(found, `${name} threads.md lacks the carried-item gating line`);
    });
  }

  test('both threads.md twins and the code-reviewer agent pin the same thread return template', () => {
    // Arrange
    const template = '<id> | <Fixed | Accepted | Obsolete | Open> | <path:line> | <reason>';
    const texts = [
      read('review-github-pull-request', 'references', 'threads.md'),
      read('review-gitlab-merge-request', 'references', 'threads.md'),
      readFileSync(join(skillsDir, '..', 'agents', 'code-reviewer.md'), 'utf8')
    ];
    // Act
    const found = texts.map((text) => text.includes(template));
    // Assert
    assert.deepEqual(found, [true, true, true]);
  });

  test('the version-resolver agent accepts kind packages and returns Versions', () => {
    // Arrange
    const text = readAgent('version-resolver');
    // Act
    const found = [
      /`kind` \(`dependencies`, `images`, or `packages`\)/.test(text),
      text.includes('Versions: <pkg: version (source)>')
    ];
    // Assert
    assert.deepEqual(found, [true, true]);
  });

  test('the change-analyzer agent accepts mode group and branch-name with the hints callers send', () => {
    // Arrange
    const text = readAgent('change-analyzer');
    // Act
    const found = [
      text.includes('`mode` (`group` | `branch-name`;'),
      text.includes('`mode=group branch=yes|no`'),
      text.includes('`base=<ref>|none`')
    ];
    // Assert
    assert.deepEqual(found, [true, true, true]);
  });
});
