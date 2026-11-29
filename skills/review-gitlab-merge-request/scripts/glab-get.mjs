// Read-only GitLab GET for review-gitlab-merge-request: checks the host and endpoint against fixed shapes, then runs `glab api --hostname <host> <endpoint>`.
// CLI: `glab-get.mjs <host> <endpoint>` prints the response body; `glab-get.mjs <host> --pages <discussions endpoint with per_page=100>` joins every page into one JSON array; exit 0 = ok, 1 = glab failed or the list is truncated, 2 = bad arguments.
import { spawnSync } from 'node:child_process';
import { realpathSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

// Runs `fn` only when this module is the entry script; an error it throws prints one stderr line and sets exit code 1.
async function runIfMain(metaUrl, fn, label) {
  if (!process.argv[1] || metaUrl !== pathToFileURL(realpathSync(process.argv[1])).href) return;
  try {
    const code = await fn();
    if (typeof code === 'number') process.exitCode = code;
  } catch (err) {
    process.stderr.write(
      `${label}: ${String(err?.message ?? err)
        .split('\n')[0]
        .slice(0, 300)}\n`
    );
    process.exitCode = 1;
  }
}

const HOST = /^[A-Za-z0-9.:-]+$/;
const ENDPOINTS = [
  /^user$/,
  /^projects\/[\w.~%-]+\/merge_requests\/\d+\/closes_issues$/,
  /^projects\/[\w.~%-]+\/merge_requests\/\d+\/discussions\?per_page=\d+&page=\d+$/,
  /^projects\/[\w.~%-]+\/merge_requests\/\d+\/approvals$/,
  /^projects\/[\w.~%-]+\/repository\/compare\?from=[0-9a-f]{40}&to=[0-9a-f]{40}$/,
  /^projects\/[\w.~%-]+\/repository\/files\/[\w.~%-]+\/raw\?ref=[\w.~%/-]+$/
];

// True when `host` is a plain hostname and `endpoint` matches one of the read-only shapes.
export function isAllowed(host, endpoint) {
  return (
    HOST.test(host) && !host.startsWith('-') && !endpoint.includes('..') && ENDPOINTS.some((re) => re.test(endpoint))
  );
}

const PAGED = /^projects\/[\w.~%-]+\/merge_requests\/\d+\/discussions\?per_page=100$/;
const PAGE_SIZE = 100;
const MAX_PAGES = 20;

// True when `host` is a plain hostname and `endpoint` is the discussions list with `per_page=100` and no `page`.
export function isPagedAllowed(host, endpoint) {
  return HOST.test(host) && !host.startsWith('-') && PAGED.test(endpoint);
}

const realDeps = {
  run: (args) => {
    const res = spawnSync('glab', args, { encoding: 'utf8', timeout: 60_000, maxBuffer: 64 * 1024 * 1024 });
    if (res.error) throw res.error;
    return { status: res.status, stdout: res.stdout ?? '', stderr: res.stderr ?? '' };
  },
  write: (text) => process.stdout.write(text),
  error: (text) => console.error(text)
};

// CLI body; returns the exit code.
export function main(argv, deps = {}) {
  const d = { ...realDeps, ...deps };
  if (argv.length === 3 && argv[1] === '--pages') return mainPaged(argv[0], argv[2], d);
  if (argv.length !== 2 || !isAllowed(argv[0], argv[1])) {
    d.error('usage: glab-get.mjs <host> <endpoint> (a read-only endpoint this skill uses)');
    return 2;
  }
  const res = d.run(['api', '--hostname', argv[0], argv[1]]);
  if (res.status !== 0) {
    d.error((res.stderr.split('\n').find((l) => l.trim()) ?? `glab exited ${res.status}`).trim().slice(0, 300));
    return 1;
  }
  d.write(res.stdout);
  return 0;
}

// Reads page 1, 2, … until a page holds fewer than 100 entries and prints the joined array; still full after MAX_PAGES → exit 1 and no output, so a partial list is never used as complete.
function mainPaged(host, endpoint, d) {
  if (!isPagedAllowed(host, endpoint)) {
    d.error('usage: glab-get.mjs <host> --pages <projects/<enc>/merge_requests/<iid>/discussions?per_page=100>');
    return 2;
  }
  const all = [];
  for (let page = 1; page <= MAX_PAGES; page += 1) {
    const res = d.run(['api', '--hostname', host, `${endpoint}&page=${page}`]);
    if (res.status !== 0) {
      d.error((res.stderr.split('\n').find((l) => l.trim()) ?? `glab exited ${res.status}`).trim().slice(0, 300));
      return 1;
    }
    const items = JSON.parse(res.stdout);
    if (!Array.isArray(items)) throw new Error(`page ${page} is not a JSON array`);
    all.push(...items);
    if (items.length < PAGE_SIZE) {
      d.write(JSON.stringify(all));
      return 0;
    }
  }
  d.error(`truncated: more than ${MAX_PAGES * PAGE_SIZE} discussions`);
  return 1;
}

await runIfMain(import.meta.url, () => main(process.argv.slice(2)), 'glab-get');
