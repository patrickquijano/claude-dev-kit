import assert from 'node:assert/strict';
import { describe, test } from 'node:test';
import {
  collect,
  frontmatterField,
  hookLines,
  isSafePath,
  main
} from '../../../../../skills/update-readme/scripts/components.mjs';

// Stub fs: `files` maps path → text; `dirs` maps path → entries.
function stub(files, dirs = {}) {
  const out = [];
  const err = [];
  return {
    out,
    err,
    readFile: (p) => files[p],
    exists: (p) => p in files,
    listDir: (p) => dirs[p] ?? [],
    log: (t) => out.push(t),
    error: (t) => err.push(t)
  };
}

describe('isSafePath', () => {
  test('accepts an absolute safe path', () => {
    // Arrange
    const paths = ['/a/b', '/x/my-plugin_1', '/My Projects/app', '/é/x'];
    // Act
    const results = paths.map((p) => isSafePath(p));
    // Assert
    assert.deepEqual(results, [true, true, true, true]);
  });

  test('rejects relative, dotdot, and control-character paths', () => {
    // Arrange
    const paths = ['a', '/a/../b', '/a\nb', '/a\u0000b'];
    // Act
    const results = paths.map((p) => isSafePath(p));
    // Assert
    assert.deepEqual(results, [false, false, false, false]);
  });
});

describe('frontmatterField', () => {
  test('reads a plain and a quoted value', () => {
    // Arrange
    const plainText = '---\nname: x\ndescription: Does it. Use now.\n---\nbody';
    const quotedText = '---\ndescription: "A: b"\n---\n';
    // Act
    const plain = frontmatterField(plainText, 'description');
    const quoted = frontmatterField(quotedText, 'description');
    // Assert
    assert.equal(plain, 'Does it. Use now.');
    assert.equal(quoted, 'A: b');
  });

  test('joins a block scalar', () => {
    // Arrange
    const text = '---\ndescription: >\n  one\n  two\nname: x\n---\n';
    // Act
    const value = frontmatterField(text, 'description');
    // Assert
    assert.equal(value, 'one two');
  });

  test('returns empty for a missing key or no frontmatter', () => {
    // Arrange
    const noKey = '---\nname: x\n---\n';
    const noFront = 'no front';
    // Act
    const results = [frontmatterField(noKey, 'description'), frontmatterField(noFront, 'name')];
    // Assert
    assert.deepEqual(results, ['', '']);
  });

  test('ignores a key that appears only in the body', () => {
    // Arrange
    const text = '---\nname: x\n---\ndescription: body\n';
    // Act
    const value = frontmatterField(text, 'description');
    // Assert
    assert.equal(value, '');
  });
});

describe('hookLines', () => {
  test('lists each event with its script and matcher, including exec-form args', () => {
    // Arrange
    const json = JSON.stringify({
      hooks: {
        Stop: [{ hooks: [{ command: 'node "${CLAUDE_PLUGIN_ROOT}/hooks/scripts/stop.mjs"' }] }],
        SubagentStop: [{ matcher: 'm', hooks: [{ command: 'node', args: ['/p/subagent-stop.mjs'] }] }]
      }
    });
    // Act
    const lines = hookLines(json);
    // Assert
    assert.deepEqual(lines, [
      'Stop — hooks/hooks.json — runs stop.mjs',
      'SubagentStop — hooks/hooks.json — runs subagent-stop.mjs (matcher m)'
    ]);
  });

  test('reports an event with no command', () => {
    // Arrange
    const json = '{"hooks":{"Stop":[]}}';
    // Act
    const lines = hookLines(json);
    // Assert
    assert.deepEqual(lines, ['Stop — hooks/hooks.json — runs no command']);
  });

  test('throws on invalid JSON', () => {
    // Arrange
    const json = '{';
    // Act
    const act = () => hookLines(json);
    // Assert
    assert.throws(act, SyntaxError);
  });

  test('throws when there is no hooks object', () => {
    // Arrange
    const json = '{}';
    // Act
    const act = () => hookLines(json);
    // Assert
    assert.throws(act, /no hooks object/);
  });
});

describe('collect', () => {
  const plugin = {
    '/r/.claude-plugin/plugin.json': '{}',
    '/r/skills/b/SKILL.md': '---\nname: b\ndescription: Bee.\n---\n',
    '/r/skills/a/SKILL.md': '---\nname: a\ndescription: Ay.\n---\n',
    '/r/agents/z.md': '---\nname: z\ndescription: Zed.\n---\n'
  };
  const dirs = {
    '/r/skills': [
      { name: 'b', dir: true },
      { name: 'a', dir: true },
      { name: 'stray.md', dir: false }
    ],
    '/r/agents': [
      { name: 'z.md', dir: false },
      { name: 'notes.txt', dir: false }
    ]
  };

  test('lists every skill and agent sorted, with counts and no hooks file', () => {
    // Arrange
    const deps = stub(plugin, dirs);
    // Act
    const text = collect('/r', deps);
    // Assert
    assert.equal(
      text,
      [
        'Skills (2):',
        'a — skills/a/SKILL.md — Ay.',
        'b — skills/b/SKILL.md — Bee.',
        'Agents (1):',
        'z — agents/z.md — Zed.',
        'Hooks (0):',
        ''
      ].join('\n')
    );
  });

  test('lists the hooks section from hooks/hooks.json', () => {
    // Arrange
    const hooks = JSON.stringify({
      hooks: {
        Stop: [
          { hooks: [{ type: 'command', command: 'node', args: ['${CLAUDE_PLUGIN_ROOT}/hooks/scripts/stop.mjs'] }] }
        ]
      }
    });
    const files = { ...plugin, '/r/hooks/hooks.json': hooks };
    // Act
    const text = collect('/r', stub(files, dirs));
    // Assert
    assert.match(text, /\nHooks \(1\):\nStop — hooks\/hooks\.json — runs stop\.mjs$/);
  });

  test('says no description for a skill without a description field', () => {
    // Arrange
    const files = { '/r/.claude-plugin/plugin.json': '{}', '/r/skills/q/SKILL.md': '---\nname: q\n---\n' };
    // Act
    const text = collect('/r', stub(files, { '/r/skills': [{ name: 'q', dir: true }] }));
    // Assert
    assert.match(text, /q — skills\/q\/SKILL\.md — no description/);
  });

  test('does not cap a long list', () => {
    // Arrange
    const files = { '/r/.claude-plugin/plugin.json': '{}' };
    const entries = [];
    for (let i = 0; i < 60; i++) {
      entries.push({ name: `s${i}`, dir: true });
      files[`/r/skills/s${i}/SKILL.md`] = `---\ndescription: d${i}\n---\n`;
    }
    // Act
    const text = collect('/r', stub(files, { '/r/skills': entries }));
    // Assert
    assert.match(text, /^Skills \(60\):/);
    assert.match(text, /s59 — skills\/s59\/SKILL\.md — d59/);
  });

  test('returns null when the root is not a plugin', () => {
    // Arrange
    const deps = stub({});
    // Act
    const text = collect('/r', deps);
    // Assert
    assert.equal(text, null);
  });

  test('skips a skill directory without SKILL.md', () => {
    // Arrange
    const files = { '/r/.claude-plugin/plugin.json': '{}' };
    // Act
    const text = collect('/r', stub(files, { '/r/skills': [{ name: 'empty', dir: true }] }));
    // Assert
    assert.match(text, /^Skills \(0\):/);
  });
});

describe('main', () => {
  test('prints the report and returns 0 for a plugin root', () => {
    // Arrange
    const d = stub({ '/r/.claude-plugin/plugin.json': '{}' });
    // Act
    const code = main(['/r/'], d);
    // Assert
    assert.equal(code, 0);
    assert.match(d.out[0], /^Skills \(0\):/);
  });

  test('prints the not-a-plugin line for a non-plugin root', () => {
    // Arrange
    const d = stub({});
    // Act
    const code = main(['/r'], d);
    // Assert
    assert.equal(code, 0);
    assert.deepEqual(d.out, ['Components: none (not a plugin)']);
  });

  test('returns 2 for a missing or unsafe argument', () => {
    // Arrange
    const d = stub({});
    // Act
    const codes = [main([], d), main(['rel'], d), main(['/a', '/b'], d)];
    // Assert
    assert.deepEqual(codes, [2, 2, 2]);
    assert.equal(d.err.length, 3);
  });
});
