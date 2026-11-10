import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { afterEach, beforeEach, test } from 'node:test';
import { fileURLToPath } from 'node:url';

const CLI = join(dirname(fileURLToPath(import.meta.url)), 'trace.mjs');
let root;

function write(path, text) {
  mkdirSync(dirname(join(root, path)), { recursive: true });
  writeFileSync(join(root, path), text);
}

function run(...args) {
  const r = spawnSync(process.execPath, [CLI, ...args], { env: { ...process.env, TRACE_ROOT: root }, encoding: 'utf8' });
  return { code: r.status, out: r.stdout, err: r.stderr };
}

const row = (out, id) => out.split('\n').find((l) => l.startsWith(`| ${id} `));

beforeEach(() => {
  root = mkdtempSync(join(tmpdir(), 'trace-'));
  write(
    'docs/requirements.md',
    '# Requirements\n\n### REQ-001: Submit a leave request\n### REQ-002: Approve | reject a request\n### REQ-003: Old idea (Withdrawn)\n## NFR\n### REQ-004 - Page loads in 2s\n',
  );
});

afterEach(() => rmSync(root, { recursive: true, force: true }));

test('fails when docs/requirements.md is missing', () => {
  rmSync(join(root, 'docs/requirements.md'));
  const r = run();
  assert.equal(r.code, 1);
  assert.match(r.err, /requirements\.md not found/);
});

test('fails when there are no REQ headings', () => {
  write('docs/requirements.md', '# Requirements\nNo IDs yet\n');
  assert.match(run().err, /no "### REQ-xxx/);
});

test('phase 1 only needs IDs; withdrawn requirements are skipped', () => {
  const r = run('--phase', '1');
  assert.equal(r.code, 0);
  assert.match(r.out, /3 requirements, 0 with gaps/);
  assert.doesNotMatch(r.out, /REQ-003/);
  assert.match(row(r.out, 'REQ-002'), /Approve \\\| reject/);
});

test('phase 2 needs a design element in architecture.md or an ADR', () => {
  write('docs/architecture.md', '## Requirement mapping\n| REQ-001 | API |\n| REQ-002 | API |\n');
  write('project/decisions/adr-001-perf.md', 'Covers REQ-004.\n');
  assert.equal(run('--phase', '2').code, 0);
  write('docs/architecture.md', '| REQ-001 | API |\n');
  const r = run('--phase', '2');
  assert.equal(r.code, 1);
  assert.match(row(r.out, 'REQ-002'), /gap: design/);
  assert.match(row(r.out, 'REQ-004'), /adr-001-perf \| — \| — \| ok/);
});

test('phase 4 needs design, tasks and tests, and lists where each is found', () => {
  write('docs/architecture.md', 'REQ-001 REQ-002 REQ-004\n');
  write('docs/tasks/EX-5.md', 'Requirement IDs: REQ-001, REQ-002\n');
  write('docs/tasks/EX-6.md', 'Requirement IDs: REQ-004\n');
  write('tests/e2e/leave.spec.ts', "test('[REQ-001] submit', () => {});\n");
  write('api/src/approve.test.ts', "it('[REQ-002] approve', () => {});\n");
  let r = run();
  assert.equal(r.code, 1);
  assert.match(row(r.out, 'REQ-001'), /EX-5 \| tests\/e2e\/leave\.spec\.ts \| ok/);
  assert.match(row(r.out, 'REQ-004'), /EX-6 \| — \| gap: tests/);
  write('api/tests/test_perf.py', 'def test_req_004():  # REQ-004\n    pass\n');
  r = run();
  assert.equal(r.code, 0);
  assert.match(r.out, /3 requirements, 0 with gaps/);
});

test('ignores REQ IDs in non-test code, node_modules and scripts', () => {
  write('docs/architecture.md', 'REQ-001 REQ-002 REQ-004\n');
  write('docs/tasks/EX-5.md', 'REQ-001 REQ-002 REQ-004\n');
  write('src/service.ts', '// REQ-001\n');
  write('node_modules/pkg/a.test.js', 'REQ-001\n');
  write('scripts/x.test.mjs', 'REQ-001\n');
  const r = run();
  assert.match(row(r.out, 'REQ-001'), /gap: tests/);
});

test('reports references to unknown requirements and writes --out', () => {
  write('docs/tasks/EX-9.md', 'REQ-099\n');
  const r = run('--phase', '1', '--out', 'docs/traceability.md');
  assert.match(r.out, /References to unknown requirements: REQ-099/);
  assert.match(readFileSync(join(root, 'docs/traceability.md'), 'utf8'), /# Requirement traceability \(phase 1\)/);
});

test('shortens long location lists and rejects a bad phase', () => {
  write('docs/architecture.md', 'REQ-001\n');
  for (const k of [1, 2, 3, 4, 5]) write(`docs/tasks/EX-${k}.md`, 'REQ-001\n');
  assert.match(row(run('--phase', '3').out, 'REQ-001'), /EX-1, EX-2, EX-3 \+2/);
  assert.match(run('--phase', '7').err, /--phase must be/);
});

test('phase 2 ignores gate packs in project/decisions but still counts ADRs', () => {
  write('project/decisions/gate-1.md', 'Traceability: REQ-001 REQ-002 REQ-004\n');
  write('project/decisions/adr-001-perf.md', 'Covers REQ-004.\n');
  const r = run('--phase', '2');
  assert.equal(r.code, 1);
  assert.match(row(r.out, 'REQ-001'), /\| — \| — \| — \| gap: design/);
  assert.match(row(r.out, 'REQ-004'), /adr-001-perf \| — \| — \| ok/);
  assert.doesNotMatch(r.out, /gate-1/);
});
