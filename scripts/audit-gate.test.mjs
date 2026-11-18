import { test } from 'node:test';
import assert from 'node:assert/strict';
import { evaluate } from './audit-gate.mjs';

const PICO = 'https://github.com/advisories/GHSA-fc5q-39xc-vjpf';
const adv = (url) => ({ url });
const base = () => ({
  vulnerabilities: {
    picomatch: { severity: 'high', via: [adv(PICO)] },
    fdir: { severity: 'high', via: ['picomatch'] },
    vite: { severity: 'high', via: ['picomatch', 'fdir'] },
  },
});

test('excepted advisory passes with a warning before expiry', () => {
  const r = evaluate(base(), '2026-11-18');
  assert.equal(r.ok, true);
  assert.match(r.messages[0], /^::warning::GHSA-fc5q-39xc-vjpf .*2026-12-18.*AIAD-249/);
});

test('the exception is still on at the expiry date and off the day after', () => {
  assert.equal(evaluate(base(), '2026-12-18').ok, true);
  const r = evaluate(base(), '2026-12-19');
  assert.equal(r.ok, false);
  assert.ok(r.messages.some((m) => m.includes('expired')));
});

test('another high advisory fails', () => {
  const a = base();
  a.vulnerabilities.lodash = { severity: 'high', via: [adv('https://github.com/advisories/GHSA-aaaa-bbbb-cccc')] };
  const r = evaluate(a, '2026-11-18');
  assert.equal(r.ok, false);
  assert.match(r.blocking[0], /lodash/);
});

test('a package with a mixed chain is not excepted', () => {
  const a = base();
  a.vulnerabilities.minimatch = { severity: 'moderate', via: [adv('https://github.com/advisories/GHSA-g3hv-75wg-m249')] };
  a.vulnerabilities.estree = { severity: 'high', via: ['minimatch', 'picomatch'] };
  const r = evaluate(a, '2026-11-18');
  assert.equal(r.ok, false);
  assert.match(r.blocking[0], /estree/);
});

test('a critical advisory fails and a moderate one passes', () => {
  const a = { vulnerabilities: { x: { severity: 'critical', via: [adv('https://github.com/advisories/GHSA-1111-2222-3333')] } } };
  assert.equal(evaluate(a, '2026-11-18').ok, false);
  const m = { vulnerabilities: { y: { severity: 'moderate', via: [adv('https://github.com/advisories/GHSA-1111-2222-3333')] } } };
  assert.equal(evaluate(m, '2026-11-18').ok, true);
});

test('unresolved links, cycles and broken output fail closed or terminate', () => {
  assert.equal(evaluate({ vulnerabilities: { z: { severity: 'high', via: ['ghost'] } } }, '2026-11-18').ok, false);
  const cyc = { vulnerabilities: { a: { severity: 'high', via: ['b'] }, b: { severity: 'high', via: ['a', adv(PICO)] } } };
  assert.equal(evaluate(cyc, '2026-11-18').ok, true);
  assert.equal(evaluate(null, '2026-11-18').ok, false);
  assert.equal(evaluate({ error: { code: 'ENOTFOUND' } }, '2026-11-18').ok, false);
});
