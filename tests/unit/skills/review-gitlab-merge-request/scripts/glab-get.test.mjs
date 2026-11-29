import assert from 'node:assert/strict';
import { describe, test } from 'node:test';
import {
  isAllowed,
  isPagedAllowed,
  main
} from '../../../../../skills/review-gitlab-merge-request/scripts/glab-get.mjs';

const SHA_A = 'a'.repeat(40);
const SHA_B = 'b'.repeat(40);
const OK = [
  'user',
  'projects/g%2Fp/repository/files/a%2Fb.js/raw?ref=abc123',
  'projects/g%2Fp/merge_requests/5/approvals',
  `projects/g%2Fp/repository/compare?from=${SHA_A}&to=${SHA_B}`,
  'projects/g%2Fp/merge_requests/5/discussions?per_page=100&page=2'
];
const BAD = [
  'users',
  'projects/7/merge_requests/5/discussions',
  'projects/7/merge_requests/5/discussions?per_page=100&page=2&x=1',
  'projects/7/merge_requests/5/discussions?page=2',
  'projects/7/merge_requests/5/discussions?per_page=100',
  'projects/7/merge_requests/5/discussions/abc?per_page=100',
  'projects/7/merge_requests/5/approvals/extra',
  'projects/7/merge_requests/5/approval_state',
  'projects/7/repository/compare?from=main&to=feature',
  `projects/7/repository/compare?from=${SHA_A}&to=${SHA_B}&straight=true`,
  `projects/7/repository/compare?from=${SHA_A}`
];

describe('isAllowed', () => {
  test('accepts the read-only endpoints the skill uses', () => {
    // Arrange
    const host = 'gitlab.example.com';
    // Act
    const results = OK.map((e) => isAllowed(host, e));
    // Assert
    assert.deepEqual(
      results,
      OK.map(() => true)
    );
  });

  test('accepts a host with a port', () => {
    // Arrange
    const host = 'gitlab.example.com:8443';
    // Act
    const result = isAllowed(host, OK[0]);
    // Assert
    assert.equal(result, true);
  });

  test('rejects endpoints outside the allowed shapes', () => {
    // Arrange
    const host = 'gitlab.example.com';
    // Act
    const results = BAD.map((e) => isAllowed(host, e));
    // Assert
    assert.deepEqual(
      results,
      BAD.map(() => false)
    );
  });

  test('rejects an option-like or malformed host', () => {
    // Arrange
    const hosts = ['--method', '-h', 'a b', ''];
    // Act
    const results = hosts.map((h) => isAllowed(h, OK[0]));
    // Assert
    assert.deepEqual(results, [false, false, false, false]);
  });

  test('rejects an option-like endpoint', () => {
    // Arrange
    const endpoint = '-X';
    // Act
    const result = isAllowed('gitlab.example.com', endpoint);
    // Assert
    assert.equal(result, false);
  });
});

describe('main', () => {
  const harness = (res) => {
    const out = { calls: [], writes: [], errors: [] };
    const deps = {
      run: (args) => {
        out.calls.push(args);
        return res;
      },
      write: (t) => out.writes.push(t),
      error: (t) => out.errors.push(t)
    };
    return { out, deps };
  };

  test('runs glab api with an argument array and prints the body', () => {
    // Arrange
    const { out, deps } = harness({ status: 0, stdout: '{"ok":1}', stderr: '' });
    // Act
    const code = main(['gitlab.example.com', OK[0]], deps);
    // Assert
    assert.equal(code, 0);
    assert.deepEqual(out.calls, [['api', '--hostname', 'gitlab.example.com', OK[0]]]);
    assert.deepEqual(out.writes, ['{"ok":1}']);
  });

  test('exits 1 with the first stderr line when glab fails', () => {
    // Arrange
    const { out, deps } = harness({ status: 1, stdout: '', stderr: '\n403 Forbidden\nmore' });
    // Act
    const code = main(['gitlab.example.com', OK[0]], deps);
    // Assert
    assert.equal(code, 1);
    assert.deepEqual(out.errors, ['403 Forbidden']);
  });

  test('exits 2 without running glab for a disallowed endpoint or extra arguments', () => {
    // Arrange
    const { out, deps } = harness({ status: 0, stdout: '', stderr: '' });
    // Act
    const codes = [
      main(['gitlab.example.com', BAD[0]], deps),
      main(['gitlab.example.com', OK[0], '--method', 'DELETE'], deps),
      main([], deps)
    ];
    // Assert
    assert.deepEqual(codes, [2, 2, 2]);
    assert.deepEqual(out.calls, []);
  });
});

describe('isPagedAllowed', () => {
  test('accepts the discussions list with per_page=100 and no page', () => {
    // Arrange
    const endpoints = [
      'projects/g%2Fp/merge_requests/5/discussions?per_page=100',
      'projects/7/merge_requests/12/discussions?per_page=100'
    ];
    // Act
    const results = endpoints.map((e) => isPagedAllowed('gitlab.example.com', e));
    // Assert
    assert.deepEqual(results, [true, true]);
  });

  test('rejects other shapes and an option-like host', () => {
    // Arrange
    const bad = [
      'projects/7/merge_requests/5/discussions?per_page=100&page=2',
      'projects/7/merge_requests/5/discussions?per_page=50',
      'projects/7/merge_requests/5/approvals',
      'projects/7/merge_requests/5/discussions?per_page=100&x=1'
    ];
    // Act
    const results = [...bad.map((e) => isPagedAllowed('gitlab.example.com', e)), isPagedAllowed('--x', bad[0])];
    // Assert
    assert.deepEqual(results, [false, false, false, false, false]);
  });
});

describe('main --pages', () => {
  const EP = 'projects/7/merge_requests/5/discussions?per_page=100';
  const pagesHarness = (pages) => {
    const out = { calls: [], writes: [], errors: [] };
    const deps = {
      run: (args) => {
        out.calls.push(args[3]);
        const body = pages[out.calls.length - 1];
        return body === undefined
          ? { status: 1, stdout: '', stderr: '404 Not Found' }
          : { status: 0, stdout: JSON.stringify(body), stderr: '' };
      },
      write: (t) => out.writes.push(t),
      error: (t) => out.errors.push(t)
    };
    return { out, deps };
  };
  const full = (n) => Array.from({ length: 100 }, (_, i) => ({ id: `${n}-${i}` }));

  test('joins pages until a short page and prints one array', () => {
    // Arrange
    const { out, deps } = pagesHarness([full(1), full(2), [{ id: 'last' }]]);
    // Act
    const code = main(['gitlab.example.com', '--pages', EP], deps);
    // Assert
    assert.equal(code, 0);
    assert.deepEqual(out.calls, [`${EP}&page=1`, `${EP}&page=2`, `${EP}&page=3`]);
    assert.equal(JSON.parse(out.writes[0]).length, 201);
  });

  test('stops after one short page', () => {
    // Arrange
    const { out, deps } = pagesHarness([[{ id: 'a' }]]);
    // Act
    const code = main(['gitlab.example.com', '--pages', EP], deps);
    // Assert
    assert.equal(code, 0);
    assert.deepEqual(out.calls, [`${EP}&page=1`]);
  });

  test('exits 1 with a truncated error and no output when every page up to the cap is full', () => {
    // Arrange
    const { out, deps } = pagesHarness(Array.from({ length: 25 }, (_, i) => full(i)));
    // Act
    const code = main(['gitlab.example.com', '--pages', EP], deps);
    // Assert
    assert.equal(code, 1);
    assert.equal(out.calls.length, 20);
    assert.deepEqual(out.writes, []);
    assert.match(out.errors[0], /^truncated: more than 2000 discussions$/);
  });

  test('exits 1 with the first stderr line when a page fails and prints nothing', () => {
    // Arrange
    const { out, deps } = pagesHarness([full(1)]);
    // Act
    const code = main(['gitlab.example.com', '--pages', EP], deps);
    // Assert
    assert.equal(code, 1);
    assert.deepEqual(out.errors, ['404 Not Found']);
    assert.deepEqual(out.writes, []);
  });

  test('exits 2 without running glab for a disallowed endpoint', () => {
    // Arrange
    const { out, deps } = pagesHarness([[]]);
    // Act
    const codes = [
      main(['gitlab.example.com', '--pages', 'projects/7/merge_requests/5/approvals'], deps),
      main(['gitlab.example.com', '--pages', `${EP}&page=2`], deps)
    ];
    // Assert
    assert.deepEqual(codes, [2, 2]);
    assert.deepEqual(out.calls, []);
  });
});
