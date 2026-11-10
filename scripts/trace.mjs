#!/usr/bin/env node
// Requirement traceability: every REQ-xxx in docs/requirements.md needs a design element, a task and a test.
//   node scripts/trace.mjs [--phase 1|2|3|4] [--out docs/traceability.md]
// --phase sets what is required at that gate: 2 = design, 3 = + tasks, 4 = + tests (default 4).
// Exit 1 when a requirement misses something its phase requires.
import { existsSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { basename, dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

// TRACE_ROOT lets the tests run against a temporary project.
const ROOT = process.env.TRACE_ROOT ?? resolve(dirname(fileURLToPath(import.meta.url)), '..');
const REQ = /\bREQ-\d{3,}\b/g;
const SKIP_DIRS = new Set(['node_modules', '.git', '.worktrees', 'dist', 'build', 'out', 'coverage', 'docs', 'scripts', '.claude', '.github']);
const TEST_FILE = /\.(test|spec)\.[cm]?[jt]sx?$|(^|\/)test_[^/]*\.py$|_test\.py$|Tests?\.cs$|(^|\/)(tests?|e2e)\//i;

function fail(msg) {
  console.error(msg);
  process.exit(1);
}

function args() {
  const a = process.argv.slice(2);
  const get = (name) => {
    const i = a.indexOf(`--${name}`);
    return i >= 0 ? a[i + 1] : undefined;
  };
  const phase = Number(get('phase') ?? 4);
  if (![1, 2, 3, 4].includes(phase)) fail('--phase must be 1, 2, 3 or 4');
  return { phase, out: get('out') };
}

function read(path) {
  return existsSync(path) ? readFileSync(path, 'utf8') : '';
}

function idsIn(text) {
  return new Set(text.match(REQ) ?? []);
}

function requirements() {
  const file = join(ROOT, 'docs/requirements.md');
  if (!existsSync(file)) fail('docs/requirements.md not found: run Discovery (product-analyst) first');
  const reqs = new Map();
  for (const line of read(file).split(/\r?\n/)) {
    const m = line.match(/^#{2,6}\s+(REQ-\d{3,})\s*[:\-–]\s*(.+?)\s*$/);
    if (m && !/withdrawn/i.test(m[2])) reqs.set(m[1], m[2]);
  }
  return reqs;
}

function markdownFiles(dir) {
  const full = join(ROOT, dir);
  if (!existsSync(full)) return [];
  return readdirSync(full).filter((f) => f.endsWith('.md')).map((f) => join(full, f));
}

function testFiles(dir = ROOT, found = []) {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    const stat = statSync(path);
    if (stat.isDirectory()) {
      if (!SKIP_DIRS.has(name)) testFiles(path, found);
    } else if (TEST_FILE.test(relative(ROOT, path).replace(/\\/g, '/')) && stat.size < 1_000_000) {
      found.push(path);
    }
  }
  return found;
}

// Maps each REQ ID to the places (labels) that mention it.
function index(files, label) {
  const map = new Map();
  for (const file of files) {
    for (const id of idsIn(read(file))) {
      if (!map.has(id)) map.set(id, new Set());
      map.get(id).add(label(file));
    }
  }
  return map;
}

const { phase, out } = args();
const reqs = requirements();
if (!reqs.size) fail('docs/requirements.md has no "### REQ-xxx: <title>" headings');

const design = index([join(ROOT, 'docs/architecture.md'), ...markdownFiles('project/decisions').filter((f) => !/^gate-/.test(basename(f)))], (f) => basename(f, '.md'));
const tasks = index(markdownFiles('docs/tasks'), (f) => basename(f, '.md'));
const tests = index(testFiles(), (f) => relative(ROOT, f).replace(/\\/g, '/'));

const required = { design: phase >= 2, tasks: phase >= 3, tests: phase >= 4 };
const cell = (map, id) => {
  const where = [...(map.get(id) ?? [])].sort();
  if (!where.length) return '—';
  return where.length > 3 ? `${where.slice(0, 3).join(', ')} +${where.length - 3}` : where.join(', ');
};

const rows = [];
const gaps = [];
for (const [id, title] of reqs) {
  const missing = Object.entries({ design, tasks, tests })
    .filter(([name, map]) => required[name] && !map.has(id))
    .map(([name]) => name);
  if (missing.length) gaps.push(id);
  rows.push(`| ${id} | ${title.replace(/\|/g, '\\|')} | ${cell(design, id)} | ${cell(tasks, id)} | ${cell(tests, id)} | ${missing.length ? `gap: ${missing.join(', ')}` : 'ok'} |`);
}

const unknown = [...new Set([...design.keys(), ...tasks.keys(), ...tests.keys()])].filter((id) => !reqs.has(id)).sort();
const report = [
  `# Requirement traceability (phase ${phase})`,
  '',
  `${reqs.size} requirements, ${gaps.length} with gaps. Required at this phase: ${Object.keys(required).filter((k) => required[k]).join(', ') || 'nothing yet (IDs only)'}.`,
  '',
  '| REQ | Title | Design | Tasks | Tests | Status |',
  '| --- | --- | --- | --- | --- | --- |',
  ...rows,
  '',
  unknown.length ? `References to unknown requirements: ${unknown.join(', ')}` : 'No references to unknown requirements.',
  '',
].join('\n');

if (out) writeFileSync(resolve(ROOT, out), report);
console.log(report);
process.exit(gaps.length ? 1 : 0);
