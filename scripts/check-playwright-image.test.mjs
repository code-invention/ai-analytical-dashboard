import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { checkPlaywrightImage } from './check-playwright-image.mjs';

const CLI = join(dirname(fileURLToPath(import.meta.url)), 'check-playwright-image.mjs');
const DIGEST = `sha256:${'a'.repeat(64)}`;
const workflow = (v) => `container:\n  image: mcr.microsoft.com/playwright:v${v}-noble@${DIGEST}\n`;
const lock = (v) => ({ packages: { 'node_modules/@playwright/test': { version: v } } });

test('the image tag equal to the lockfile version has no problems', () => {
  assert.deepEqual(checkPlaywrightImage(workflow('1.65.1'), lock('1.65.1')), []);
});

test('a different image tag is reported', () => {
  const problems = checkPlaywrightImage(workflow('1.65.0'), lock('1.65.1'));
  assert.equal(problems.length, 1);
  assert.match(problems[0], /v1\.65\.0 differs from @playwright\/test 1\.65\.1/);
});

test('a missing image or a missing lockfile entry is reported', () => {
  assert.equal(checkPlaywrightImage('jobs: {}', lock('1.65.1')).length, 1);
  assert.equal(checkPlaywrightImage(workflow('1.65.1'), { packages: {} }).length, 1);
  assert.equal(checkPlaywrightImage('image: mcr.microsoft.com/playwright:v1.65.1-noble', lock('1.65.1')).length, 1);
});

test('the CLI exits 1 on a mismatch, 0 on a match and 2 without arguments', () => {
  const dir = mkdtempSync(join(tmpdir(), 'pw-'));
  const lockPath = join(dir, 'lock.json');
  const okPath = join(dir, 'ok.yml');
  const badPath = join(dir, 'bad.yml');
  writeFileSync(lockPath, JSON.stringify(lock('1.65.1')));
  writeFileSync(okPath, workflow('1.65.1'));
  writeFileSync(badPath, workflow('1.64.0'));
  const run = (...args) => spawnSync(process.execPath, [CLI, ...args], { encoding: 'utf8' });
  assert.equal(run(okPath, lockPath).status, 0);
  const bad = run(badPath, lockPath);
  assert.equal(bad.status, 1);
  assert.match(bad.stderr, /differs/);
  assert.equal(run().status, 2);
});
