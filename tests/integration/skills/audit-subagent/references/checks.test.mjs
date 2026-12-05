import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { describe, test } from 'node:test';

const root = new URL('../../../../../skills/', import.meta.url);
const read = (rel) => readFileSync(new URL(rel, root), 'utf8');
const checks = read('audit-subagent/references/checks.md');
const snapshot = read('build-subagent/references/docs-snapshot.md');
const checker = read('build-subagent/scripts/check_agent.py');

const quoted = (text) => [...text.matchAll(/"([a-z]+)"/g)].map((m) => m[1]);
const ticked = (text) => [...text.matchAll(/`([a-z]+)`/g)].map((m) => m[1]);
const gateRows = (text) => text.split('\n').filter((line) => /^\| v\d+\.\d+\.\d+ /.test(line));
const gateText = (text) => gateRows(text).join('\n');
const f9Row = (text) => text.split('\n').find((line) => line.startsWith('| F9 '));
const f9Colors = (text) => ticked(f9Row(text).split('|')[4]).slice(0, 8);
const snapshotColors = (text) =>
  ticked(
    text
      .split('\n')
      .find((line) => line.startsWith('| `color`'))
      .split('|')[2]
  ).slice(0, 8);

describe('audit-subagent checks.md copied facts', () => {
  test('the F9 color list equals the docs snapshot and check-agent', () => {
    // Arrange
    const checkerLine = checker.split('\n').find((line) => line.trim().startsWith('"color": ['));
    // Act
    const fromSnapshot = snapshotColors(snapshot);
    const fromChecker = quoted(checkerLine.slice(checkerLine.indexOf('[')));
    const fromChecks = f9Colors(checks);
    // Assert
    assert.equal(fromSnapshot.length, 8);
    assert.deepEqual(fromChecker, fromSnapshot);
    assert.deepEqual(fromChecks, fromSnapshot);
  });

  test('the version-gate table equals the docs snapshot table', () => {
    // Arrange
    const fromSnapshot = gateText(snapshot);
    // Act
    const fromChecks = gateText(checks);
    // Assert
    assert.ok(fromSnapshot.length > 0);
    assert.equal(fromChecks, fromSnapshot);
  });

  test('checks.md names no build-subagent path', () => {
    // Arrange
    const text = checks;
    // Act
    const found = text.includes('build-subagent/');
    // Assert
    assert.equal(found, false);
  });

  test('a drifted color list or gate row is detected', () => {
    // Arrange
    const gateRow = gateRows(checks)[0];
    const version = /^\| (v\d+\.\d+\.\d+) /.exec(gateRow)[1];
    const f9Original = f9Row(checks);
    const color = ticked(f9Original.split('|')[4])[0];
    const drifted = checks
      .replace(gateRow, gateRow.replace(version, `${version}9`))
      .replace(f9Original, f9Original.replace(`\`${color}\`, `, ''));
    // Act
    const gatesMatch = gateText(drifted) === gateText(snapshot);
    const colorsMatch = f9Colors(drifted).join() === snapshotColors(snapshot).join();
    // Assert
    assert.equal(gatesMatch, false);
    assert.equal(colorsMatch, false);
  });
});
