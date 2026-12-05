import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { describe, test } from 'node:test';
import { fileURLToPath } from 'node:url';

const ROOT = fileURLToPath(new URL('../../../', import.meta.url));
const readJson = (path) => JSON.parse(readFileSync(`${ROOT}${path}`, 'utf8'));

describe('jsconfig.json', () => {
  test('leaves type checking off', () => {
    // Arrange
    const config = readJson('jsconfig.json');
    // Act
    const { checkJs } = config.compilerOptions;
    // Assert
    assert.equal(checkJs, false);
  });

  test('includes every ES module folder and not agents', () => {
    // Arrange
    const config = readJson('jsconfig.json');
    // Act
    const { include } = config;
    // Assert
    assert.deepEqual(include, [
      'hooks/**/*.mjs',
      'tests/**/*.mjs',
      'tests/**/.claude/**/*.mjs',
      'tests/**/.husky/**/*.mjs',
      '.claude/**/*.mjs',
      '.husky/**/*.mjs',
      'skills/**/*.mjs',
      'eslint.config.mjs'
    ]);
    assert.ok(!include.includes('agents/**/*.mjs'));
  });
});

describe('.claude/settings.json', () => {
  test('enables typescript-lsp and registers no marketplace path', () => {
    // Arrange
    const raw = readFileSync(`${ROOT}.claude/settings.json`, 'utf8');
    const settings = JSON.parse(raw);
    // Act
    const { enabledPlugins } = settings;
    // Assert
    assert.equal(enabledPlugins['typescript-lsp@claude-plugins-official'], true);
    assert.ok(!('extraKnownMarketplaces' in settings));
    assert.ok(!raw.includes('/Users/'));
    assert.ok(!raw.includes('/home/'));
  });
});
