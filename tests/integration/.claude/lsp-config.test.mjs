import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { describe, test } from 'node:test';
import { fileURLToPath } from 'node:url';

const ROOT = fileURLToPath(new URL('../../../', import.meta.url));
const readJson = (path) => JSON.parse(readFileSync(`${ROOT}${path}`, 'utf8'));

const PLUGIN_DIR = '.claude/lsp-marketplace/plugins/cdk-lsp-servers';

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

describe('local LSP marketplace', () => {
  test('lists one inline plugin with its servers file and no plugin.json', () => {
    // Arrange
    const marketplace = readJson('.claude/lsp-marketplace/.claude-plugin/marketplace.json');
    // Act
    const { plugins } = marketplace;
    // Assert
    assert.equal(plugins.length, 1);
    assert.ok(plugins.every((entry) => entry.strict === false && entry.source.startsWith('./')));
    assert.ok(plugins.every((entry) => entry.lspServers === './.lsp.json'));
    assert.ok(!existsSync(`${ROOT}${PLUGIN_DIR}/.claude-plugin/plugin.json`));
  });

  test('declares a command and dotted extensions for every server', () => {
    // Arrange
    const servers = Object.values(readJson(`${PLUGIN_DIR}/.lsp.json`));
    // Act
    const extensions = servers.flatMap((server) => Object.keys(server.extensionToLanguage));
    // Assert
    assert.ok(servers.length > 0);
    assert.ok(servers.every((server) => typeof server.command === 'string' && server.command !== ''));
    assert.ok(extensions.every((ext) => ext.startsWith('.')));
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

  test('local plugin id matches the id developers enable per machine', () => {
    // Arrange
    const marketplace = readJson('.claude/lsp-marketplace/.claude-plugin/marketplace.json');
    // Act
    const id = `${marketplace.plugins[0].name}@${marketplace.name}`;
    // Assert
    assert.equal(id, 'cdk-lsp-servers@cdk-lsp');
  });
});
