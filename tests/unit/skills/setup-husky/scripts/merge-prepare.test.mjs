import assert from 'node:assert/strict';
import { describe, test } from 'node:test';
import { main, mergePrepare, readPrepare, target } from '../../../../../skills/setup-husky/scripts/merge-prepare.mjs';

describe('readPrepare', () => {
  test('returns scripts.prepare', () => {
    // Act
    const result = readPrepare('{"scripts":{"prepare":"tsc && husky install"}}');
    // Assert
    assert.equal(result, 'tsc && husky install');
  });

  test('returns prepare when it sits among several scripts', () => {
    // Act
    const result = readPrepare('{"name":"x","scripts":{"build":"b","prepare":"husky"}}');
    // Assert
    assert.equal(result, 'husky');
  });

  test('returns undefined when scripts or prepare is absent or not a string', () => {
    // Act
    const results = [readPrepare('{}'), readPrepare('{"scripts":{}}'), readPrepare('{"scripts":{"prepare":1}}')];
    // Assert
    assert.deepEqual(results, [undefined, undefined, undefined]);
  });

  test('throws on invalid JSON', () => {
    // Act
    const act = () => readPrepare('{nope');
    // Assert
    assert.throws(act, SyntaxError);
  });
});

describe('target', () => {
  test('returns husky at the git root', () => {
    // Arrange
    const pkg = '.';
    // Act
    const result = target(pkg);
    // Assert
    assert.equal(result, 'husky');
  });

  test('returns a cd form for a nested package', () => {
    // Arrange
    const pkg = 'packages/app';
    // Act
    const result = target(pkg);
    // Assert
    assert.equal(result, 'cd ../.. && husky packages/app/.husky');
  });

  test('treats an empty package as the root', () => {
    // Arrange
    const pkg = '';
    // Act
    const result = target(pkg);
    // Assert
    assert.equal(result, 'husky');
  });

  test('does not return the root form for a nested package', () => {
    // Arrange
    const pkg = 'web';
    // Act
    const result = target(pkg);
    // Assert
    assert.notEqual(result, 'husky');
  });
});

describe('mergePrepare', () => {
  test('sets the target when prepare is absent', () => {
    // Arrange
    const input = { pkg: '.' };
    // Act
    const result = mergePrepare(input);
    // Assert
    assert.deepEqual(result, { prepare: 'husky', action: 'set' });
  });

  test('keeps a prepare that already holds the target', () => {
    // Arrange
    const input = { pkg: '.', existing: 'tsc && husky' };
    // Act
    const result = mergePrepare(input);
    // Assert
    assert.deepEqual(result, { prepare: 'tsc && husky', action: 'unchanged' });
  });

  test('replaces a legacy husky segment and keeps the others in order', () => {
    // Arrange
    const input = { pkg: '.', existing: 'tsc && husky install && build' };
    // Act
    const result = mergePrepare(input);
    // Assert
    assert.deepEqual(result, { prepare: 'tsc && husky && build', action: 'replaced' });
  });

  test('replaces a cd segment that belongs to the husky segment', () => {
    // Arrange
    const input = { pkg: 'web', existing: 'cd .. && husky install web/.husky' };
    // Act
    const result = mergePrepare(input);
    // Assert
    assert.deepEqual(result, { prepare: 'cd .. && husky web/.husky', action: 'replaced' });
  });

  test('appends the target after existing commands when no husky segment exists', () => {
    // Arrange
    const input = { pkg: '.', existing: 'tsc' };
    // Act
    const result = mergePrepare(input);
    // Assert
    assert.deepEqual(result, { prepare: 'tsc && husky', action: 'merged' });
  });

  test('does not touch an unrelated cd segment', () => {
    // Arrange
    const input = { pkg: '.', existing: 'cd tools && build' };
    // Act
    const result = mergePrepare(input);
    // Assert
    assert.equal(result.prepare, 'cd tools && build && husky');
  });

  test('does not treat a similarly named command as husky', () => {
    // Arrange
    const input = { pkg: '.', existing: 'huskyfy run' };
    // Act
    const result = mergePrepare(input);
    // Assert
    assert.equal(result.action, 'merged');
  });
});

describe('main', () => {
  test('logs the merge result as JSON', () => {
    // Arrange
    const lines = [];
    const deps = { log: (line) => lines.push(line) };
    // Act
    const code = main(['--pkg', '.', '--existing', 'husky install'], deps);
    // Assert
    assert.equal(code, 0);
    assert.deepEqual(JSON.parse(lines[0]), { prepare: 'husky', action: 'replaced' });
  });

  test('logs a set result for a missing existing value', () => {
    // Arrange
    const lines = [];
    const deps = { log: (line) => lines.push(line) };
    // Act
    main(['--pkg', 'web'], deps);
    // Assert
    assert.equal(JSON.parse(lines[0]).action, 'set');
  });

  test('reads the existing script from --existing-file', () => {
    // Arrange
    const lines = [];
    const paths = [];
    const deps = {
      log: (line) => lines.push(line),
      realpath: (p) => p,
      tmpdirs: () => ['/s'],
      readFile: (p) => {
        paths.push(p);
        return 'tsc && husky install\n';
      }
    };
    // Act
    main(['--pkg', '.', '--existing-file', '/s/prepare.txt'], deps);
    // Assert
    assert.deepEqual(paths, ['/s/prepare.txt']);
    assert.deepEqual(JSON.parse(lines[0]), { prepare: 'tsc && husky', action: 'replaced' });
  });

  test('exits 2 without reading an --existing-file outside the temp directory', () => {
    // Arrange
    const reads = [];
    const errors = [];
    const deps = {
      log: () => {},
      error: (t) => errors.push(t),
      realpath: (p) => p,
      tmpdirs: () => ['/s'],
      readFile: (p) => reads.push(p)
    };
    // Act
    const code = main(['--pkg', '.', '--existing-file', '/home/u/.env'], deps);
    // Assert
    assert.equal(code, 2);
    assert.deepEqual(reads, []);
    assert.match(errors[0], /inside the temp directory/);
  });

  test('exits 2 for an --existing-file that holds more than one line', () => {
    // Arrange
    const errors = [];
    const lines = [];
    const deps = {
      log: (t) => lines.push(t),
      error: (t) => errors.push(t),
      realpath: (p) => p,
      tmpdirs: () => ['/s'],
      readFile: () => '-----BEGIN KEY-----\nsecret\n'
    };
    // Act
    const code = main(['--pkg', '.', '--existing-file', '/s/k.txt'], deps);
    // Assert
    assert.equal(code, 2);
    assert.deepEqual(lines, []);
    assert.match(errors[0], /single script line/);
  });

  test('replaces a legacy husky segment read from --package-json', () => {
    // Arrange
    const lines = [];
    const deps = { log: (line) => lines.push(line), readFile: () => '{"scripts":{"prepare":"tsc && husky install"}}' };
    // Act
    main(['--pkg', '.', '--package-json', '/r/package.json'], deps);
    // Assert
    assert.deepEqual(JSON.parse(lines[0]), { prepare: 'tsc && husky', action: 'replaced' });
  });

  // Runs `main` with stubs and returns the exit code with the error lines.
  const failing = (argv) => {
    const errors = [];
    const deps = { log: () => {}, error: (t) => errors.push(t), readFile: () => '' };
    return { code: main(argv, deps), errors };
  };

  test('exits 2 when a path has a .. segment', () => {
    // Arrange
    const argv = ['--pkg', '.', '--package-json', '/r/../etc/package.json'];
    // Act
    const { code, errors } = failing(argv);
    // Assert
    assert.deepEqual([code, errors.length], [2, 1]);
    assert.match(errors[0], /must not contain a \.\. segment/);
  });

  test('exits 2 when --existing-file has a .. segment', () => {
    // Arrange
    const argv = ['--pkg', '.', '--existing-file', '../secret.txt'];
    // Act
    const { code, errors } = failing(argv);
    // Assert
    assert.deepEqual([code, errors.length], [2, 1]);
    assert.match(errors[0], /must not contain a \.\. segment/);
  });

  test('exits 2 when --existing-file is a relative path', () => {
    // Arrange
    const argv = ['--pkg', '.', '--existing-file', 'prepare.txt'];
    // Act
    const { code, errors } = failing(argv);
    // Assert
    assert.deepEqual([code, errors.length], [2, 1]);
    assert.match(errors[0], /existingFile must be an absolute path/);
  });

  test('exits 2 when --package-json is a relative path', () => {
    // Arrange
    const argv = ['--pkg', '.', '--package-json', 'package.json'];
    // Act
    const { code, errors } = failing(argv);
    // Assert
    assert.deepEqual([code, errors.length], [2, 1]);
    assert.match(errors[0], /packageJson must be an absolute path/);
  });

  test('exits 2 when --package-json is not named package.json', () => {
    // Arrange
    const argv = ['--pkg', '.', '--package-json', '/r/other.json'];
    // Act
    const { code, errors } = failing(argv);
    // Assert
    assert.deepEqual([code, errors.length], [2, 1]);
    assert.match(errors[0], /--package-json must end in \/package\.json/);
  });

  test('exits 2 when --package-json ends in a name that only contains package.json', () => {
    // Arrange
    const argv = ['--pkg', '.', '--package-json', '/r/mypackage.json'];
    // Act
    const { code, errors } = failing(argv);
    // Assert
    assert.deepEqual([code, errors.length], [2, 1]);
    assert.match(errors[0], /--package-json must end in \/package\.json/);
  });

  test('exits 2 when --pkg is the last argument with no value', () => {
    // Arrange
    const argv = ['--pkg'];
    // Act
    const { code, errors } = failing(argv);
    // Assert
    assert.deepEqual([code, errors.length], [2, 1]);
    assert.match(errors[0], /--pkg needs a value/);
  });

  test('exits 2 when a source flag is the last argument with no value', () => {
    // Arrange
    const argv = ['--pkg', '.', '--existing-file'];
    // Act
    const { code, errors } = failing(argv);
    // Assert
    assert.deepEqual([code, errors.length], [2, 1]);
    assert.match(errors[0], /--existing-file needs a value/);
  });

  test('reads scripts.prepare from --package-json and sets when it is absent', () => {
    // Arrange
    const lines = [];
    const paths = [];
    const deps = {
      log: (line) => lines.push(line),
      readFile: (p) => {
        paths.push(p);
        return '{"name":"x"}';
      }
    };
    // Act
    main(['--pkg', '.', '--package-json', '/r/package.json'], deps);
    // Assert
    assert.deepEqual(paths, ['/r/package.json']);
    assert.deepEqual(JSON.parse(lines[0]), { prepare: 'husky', action: 'set' });
  });

  test('exits 2 when two existing sources are given', () => {
    // Arrange
    const argv = ['--pkg', '.', '--existing', 'a', '--existing-file', '/f'];
    // Act
    const { code, errors } = failing(argv);
    // Assert
    assert.deepEqual([code, errors.length], [2, 1]);
    assert.match(errors[0], /use only one of/);
  });

  test('throws a fixed message when --package-json is not valid JSON', () => {
    // Arrange
    const deps = { log: () => {}, readFile: () => '{nope' };
    // Act
    const act = () => main(['--pkg', '.', '--package-json', '/r/package.json'], deps);
    // Assert
    assert.throws(act, /^Error: --package-json is not valid JSON$/);
  });

  test('exits 2 when --pkg is missing', () => {
    // Arrange
    const argv = [];
    // Act
    const { code, errors } = failing(argv);
    // Assert
    assert.deepEqual([code, errors.length], [2, 1]);
    assert.match(errors[0], /--pkg is required/);
  });

  test('exits 2 on an unknown argument', () => {
    // Arrange
    const argv = ['--bogus', 'x'];
    // Act
    const { code, errors } = failing(argv);
    // Assert
    assert.deepEqual([code, errors.length], [2, 1]);
    assert.match(errors[0], /unknown argument/);
  });
});
