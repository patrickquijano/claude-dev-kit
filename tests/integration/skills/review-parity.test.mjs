import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const read = (...parts) => readFileSync(join(root, ...parts), 'utf8');
const skills = ['review-code-changes', 'review-github-pull-request', 'review-gitlab-merge-request'];
const twins = [
  { skill: 'review-github-pull-request', unit: 'thread' },
  { skill: 'review-gitlab-merge-request', unit: 'discussion' }
];
const sources = [
  { name: 'agents/code-reviewer.md', text: read('agents', 'code-reviewer.md') },
  ...skills.map((s) => ({ name: `${s}/SKILL.md`, text: read('skills', s, 'SKILL.md') }))
];
const START = 'Each finding carries exactly one severity:';
const END = /Finding key: [^\n]*\n/;
const block = (text) => {
  const a = text.indexOf(START);
  const m = END.exec(text.slice(a));
  return a < 0 || !m ? '' : text.slice(a, a + m.index + m[0].length);
};

describe('review severity text', () => {
  test('is identical in the agent and the three skills', () => {
    // Arrange
    const reference = block(sources[0].text);
    // Act
    const differing = sources.filter((s) => block(s.text) !== reference).map((s) => s.name);
    // Assert
    assert.notEqual(reference, '');
    assert.deepEqual(differing, []);
  });

  test('gives every severity a calibration anchor', () => {
    // Arrange
    const levels = ['critical', 'major', 'minor', 'nit', 'question'];
    const text = block(sources[0].text);
    // Act
    const missing = levels.filter(
      (l) => !text.split('\n').some((line) => line.startsWith(`- \`${l}\``) && line.includes(' Anchor: '))
    );
    // Assert
    assert.deepEqual(missing, []);
  });

  test('lets only critical, major, and minor block and carries a line-free key', () => {
    // Arrange
    const text = block(sources[0].text);
    // Act
    const rule =
      /Only `critical`, `major`, and `minor` block, in every skill and every round; `nit` and `question` are posted or listed but never block, and are fixed once after approval where the skill says so\./.test(
        text
      );
    const key = /Finding key: `<file>:<category>:<short-description>`.*no line number/.test(text);
    // Assert
    assert.ok(rule, 'blocking rule missing');
    assert.ok(key, 'finding key missing');
  });

  test('has no stale minor-gating or local-only blocking sentence anywhere in the review files', () => {
    // Arrange
    const stale =
      /must be resolved before approval|In local review, only critical and major block|Only `critical` and `major` block|`minor`: real issue with limited impact; never blocks/;
    const files = [
      { name: 'agents/code-reviewer.md', text: read('agents', 'code-reviewer.md') },
      ...skills.flatMap((s) =>
        [
          'SKILL.md',
          'references/review.md',
          'references/analyze.md',
          'references/threads.md',
          'references/post.md'
        ].flatMap((f) => {
          try {
            return [{ name: `skills/${s}/${f}`, text: read('skills', s, f) }];
          } catch (err) {
            if (err?.code !== 'ENOENT') throw err;
            return [];
          }
        })
      )
    ];
    // Act
    const hits = files.filter((file) => stale.test(file.text)).map((file) => file.name);
    // Assert
    assert.deepEqual(hits, []);
  });

  test('agent sets APPROVE when no critical, major, or minor finding exists and caps thread reasons', () => {
    // Arrange
    const agent = sources[0].text;
    // Act
    const verdict =
      /Set `Verdict:` .* to `BLOCK` when any finding is `critical`, `major`, or `minor`, else `APPROVE`\./.test(agent);
    const cap =
      /Kind `threads`: one line per listed thread id, never dropped,.*at most 20 words and never cap the number of lines\./.test(
        agent
      );
    // Assert
    assert.ok(verdict, 'verdict rule missing');
    assert.ok(cap, 'threads return cap missing');
  });
});

describe('review PR and MR twins stay symmetric', () => {
  for (const { skill, unit } of twins) {
    const skillMd = read('skills', skill, 'SKILL.md');
    const analyze = read('skills', skill, 'references', 'analyze.md');
    const threads = read('skills', skill, 'references', 'threads.md');
    const post = read('skills', skill, 'references', 'post.md');

    test(`${skill} gates on critical, major, and minor ${unit}s only`, () => {
      // Arrange
      const rule = `- Gating ${unit}s are the own \`[critical]\`, \`[major]\`, and \`[minor]\` ${unit}s, cleared only when resolved. \`[nit]\` and \`[question]\` ${unit}s never gate`;
      // Act
      const found = skillMd.split('\n').some((line) => line.startsWith(rule));
      // Assert
      assert.ok(found, 'gating rule missing');
    });

    test(`${skill} verdict table blocks on critical, major, or minor and approves with non-blocking items`, () => {
      // Arrange
      const blocking = /or any kept `critical`, `major`, or `minor` finding \| `REQUEST_CHANGES` \|/;
      const approving =
        /\| Otherwise; kept `nit`, `question`, and `Unverified` items are non-gating \(the first two posted\) \| `APPROVE` \|/;
      // Act
      const results = [blocking.test(analyze), approving.test(analyze)];
      // Assert
      assert.deepEqual(results, [true, true]);
    });

    test(`${skill} re-reviews only the delta since the approved SHA with a full-diff fallback`, () => {
      // Arrange
      const mode =
        /^- Own approval and the head SHA differs → \*\*re-review\*\*: only the first review covers the whole (PR|MR), so the scope is the changes since the approved SHA/m;
      const fallback = /When there is no last reviewed SHA or that compare fails/;
      const stale = /→ \*\*first review\*\* \(a new summary; later runs use the newest\)/;
      // Act
      const results = [mode.test(threads), fallback.test(analyze), stale.test(threads)];
      // Assert
      assert.deepEqual(results, [true, true, false]);
    });

    test(`${skill} lists dropped re-review findings in the summary`, () => {
      // Arrange
      const rule = /listed in the summary under `Dropped:` as `<key \[severity\]>`/;
      const summary = /the re-review `Dropped:` items/;
      // Act
      const results = [rule.test(analyze), summary.test(post)];
      // Assert
      assert.deepEqual(results, [true, true]);
    });

    test(`${skill} downgrades a finding with no evidence or low confidence`, () => {
      // Arrange
      const rule =
        /a missing or `low` one is downgraded to `question`, and a `critical`, `major`, or `minor` needs quoted evidence and at least `medium`/;
      // Act
      const found = rule.test(analyze);
      // Assert
      assert.ok(found);
    });

    test(`${skill} matches own ${unit}s and duplicates by a line-free key`, () => {
      // Arrange
      const own = /same finding key: the same path and issue, whatever the line/;
      const stale = /overlapping line|path \+ line \+ issue/;
      // Act
      const results = [own.test(analyze), stale.test(analyze)];
      // Assert
      assert.deepEqual(results, [true, false]);
    });

    test(`${skill} fixes through the address skill, then re-judges only its own ${unit}s`, () => {
      // Arrange
      const addr =
        skill === 'review-github-pull-request'
          ? 'address-github-pull-request-review'
          : 'address-gitlab-merge-request-review';
      const exception = `The one exception is the address-skill invocation in steps 8g and 9b: the invoked \`cdk:${addr}\` skill alone edits, commits, and pushes, under its own guards`;
      const loop =
        /- Fix loop: after step 8 .* at most 3 rounds and only while the blocking count decreases, plus one post-approval invocation with `--nits-only` \(step 9b\);/;
      const step = /9\. \*\*Re-judge the fixes\*\*.*no first-review kind, no sweep, no new/;
      const fixLoop = /## Fix loop[\s\S]*no new finding enters[\s\S]*Leave `Last reviewed SHA:` as it was/;
      const stale = /invoke the address skills\.|One pass per invocation/;
      // Act
      const results = [
        skillMd.includes(exception),
        loop.test(skillMd),
        step.test(skillMd),
        fixLoop.test(post),
        stale.test(skillMd)
      ];
      // Assert
      assert.deepEqual(results, [true, true, true, true, false]);
    });

    test(`${skill} reviews the nit-pass delta before keeping the approval and never approves unreviewed fix code`, () => {
      // Arrange
      const step =
        /9b\. \*\*Nit pass\.\*\* Verdict `APPROVE`.*`--nits-only`.*Then review the pushed delta \(critical, major, minor only\) before keeping the approval;.*No re-judge\./;
      const section =
        /## Nit pass[\s\S]*`Result: done`[\s\S]*review that delta before keeping the approval[\s\S]*`compare-diff`[\s\S]*Not pushed or no commit → nothing more is written and the approval stands/;
      const noApprove = /never `(?:APPROVE|approve)`, because nothing reviewed the pushed code/;
      const stale = /stale-approval/;
      const ownPhrase = skill === 'review-github-pull-request' ? /never `APPROVE` here/ : /never `approve`s here/;
      // Act
      const results = [
        step.test(skillMd),
        section.test(post),
        noApprove.test(post),
        ownPhrase.test(skillMd),
        stale.test(post),
        stale.test(skillMd)
      ];
      // Assert
      assert.deepEqual(results, [true, true, true, true, false, false]);
    });

    test(`${skill} posts non-blocking items under one cap of 5`, () => {
      // Arrange
      const rule = /at most 5 inline non-blocking `nit` or `question` findings/;
      // Act
      const found = rule.test(post);
      // Assert
      assert.ok(found);
    });
  }

  test('both twins print a Tool line in the Output', () => {
    // Arrange
    const lines = {
      'review-github-pull-request': 'mcp | gh | mcp+gh',
      'review-gitlab-merge-request': 'mcp | glab | mcp+glab'
    };
    // Act
    const results = twins.map(({ skill }) => read('skills', skill, 'SKILL.md').includes(`\nTool: ${lines[skill]}\n`));
    // Assert
    assert.deepEqual(results, [true, true]);
  });

  test('neither twin skill description says "in full"', () => {
    // Arrange
    const descriptions = twins.map(
      ({ skill }) => /^description: '?(.*?)'?$/m.exec(read('skills', skill, 'SKILL.md'))[1]
    );
    // Act
    const inFull = descriptions.some((d) => /in full/.test(d));
    // Assert
    assert.equal(inFull, false);
  });

  test('threads.md Mode rules match across the twins apart from host terms', () => {
    // Arrange
    const texts = twins.map(({ skill }) => read('skills', skill, 'references', 'threads.md'));
    const noDigest = twins.filter((_, i) => !texts[i].includes('## Digest')).map(({ skill }) => skill);
    const modes = texts.map((t) =>
      t.slice(t.indexOf('- No own summary'), t.indexOf('## Digest')).replace(/\b(PR|MR)\b/g, 'X')
    );
    // Act
    const same = modes[0] === modes[1];
    // Assert
    assert.deepEqual(noDigest, [], 'threads.md has no ## Digest heading');
    assert.notEqual(modes[0], '');
    assert.notEqual(modes[1], '');
    assert.ok(same, 'Mode rules differ between the twins');
  });
});

describe('review-code-changes re-review state', () => {
  const skillMd = read('skills', 'review-code-changes', 'SKILL.md');
  const review = read('skills', 'review-code-changes', 'references', 'review.md');
  const commands = read('skills', 'review-code-changes', 'references', 'commands.md');

  test('keeps state in auto memory under a scoped grant and falls back to full scope', () => {
    // Arrange
    const grant = /^allowed-tools: .*Edit\(\/\/\*\*\/memory\/cdk-review-state-\*\.md\)/m;
    const rule = /^- Re-review state: only the first review of a branch covers the whole scope;/m;
    const fallback = /means full scope, never an error, and state is written only after a completed review/;
    // Act
    const results = [grant.test(skillMd), rule.test(skillMd), fallback.test(skillMd)];
    // Assert
    assert.deepEqual(results, [true, true, true]);
  });

  test('validates the branch line and commit, and writes only after a completed review', () => {
    // Arrange
    const valid = /valid only when its `branch:` line equals the current branch exactly/;
    const write = /Write \(step 9\): only after a completed review, meaning `Result: done` or a stop of `round cap`/;
    const delta = /the first-review kinds run on the delta manifest and keep every severity/;
    // Act
    const results = [valid.test(review), write.test(review), delta.test(review)];
    // Assert
    assert.deepEqual(results, [true, true, true]);
  });

  test('passes --since to scope and reads the branch through a granted command', () => {
    // Arrange
    const scope = /diff-manifest\.mjs scope --root <root> \[--since <commit>\]/;
    const branch = /\| `branch` \| `git branch --show-current` \|/;
    const grant = /^allowed-tools: .*Bash\(git branch --show-current\)/m;
    // Act
    const results = [scope.test(commands), branch.test(commands), grant.test(skillMd)];
    // Assert
    assert.deepEqual(results, [true, true, true]);
  });

  test('prints the Mode line and no Dropped line in the Output', () => {
    // Arrange
    const mode = /^Mode: full \| delta since <short sha> \(<p> prior blocking: <f> fixed, <o> open\)$/m;
    const dropped = /^Dropped:/m;
    // Act
    const results = [mode.test(skillMd), dropped.test(skillMd)];
    // Assert
    assert.deepEqual(results, [true, false]);
  });
});
