import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { after, before, describe, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { parse, stringify } from 'yaml';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const CLI = join(ROOT, 'scripts', 'validate-project.mjs');
const EXAMPLE = join(ROOT, 'project', 'project.example.yaml');
const URL_A = 'https://claude.ai/artifact/K34L6AoAmeGeGj2UJEPXwc';
const URL_B = 'https://claude.ai/artifact/7kAm8MGCYCuF18kU8MLb2U';
const both = { provider: 'claude-design', url: URL_A, design_system_url: URL_B };
const bad = (url) => ({ ...both, url });
const badDs = (design_system_url) => ({ ...both, design_system_url });

let dir;
before(() => {
  dir = mkdtempSync(join(tmpdir(), 'validate-project-'));
});
after(() => rmSync(dir, { recursive: true, force: true }));

function validate(file) {
  const r = spawnSync(process.execPath, [CLI, file], { encoding: 'utf8' });
  return { code: r.status, output: `${r.stdout}${r.stderr}` };
}

function validateWithDesign(design, name) {
  const data = parse(readFileSync(EXAMPLE, 'utf8'));
  if (design === undefined) delete data.design;
  else data.design = design;
  const file = join(dir, `${name}.yaml`);
  writeFileSync(file, stringify(data));
  return validate(file);
}

// [name, design block (undefined = no block), valid?, path expected in the error output]
const cases = [
  ['no design block', undefined, true],
  ['provider none with no URLs', { provider: 'none' }, true],
  ['provider none with a url', { provider: 'none', url: URL_A }, false, '/design'],
  ['claude-design with url and design_system_url', both, true],
  ['claude-design missing url', { provider: 'claude-design', design_system_url: URL_B }, false, '/design'],
  ['claude-design missing design_system_url', { provider: 'claude-design', url: URL_A }, false, '/design'],
  ['url with a query string', bad(`${URL_A}?token=abc`), false, '/design/url'],
  ['url with a fragment', bad(`${URL_A}#x`), false, '/design/url'],
  ['url on a foreign host', bad('https://evil.example/x'), false, '/design/url'],
  ['url with a userinfo trick', bad('https://claude.ai@evil.example/x'), false, '/design/url'],
  ['url on a look-alike subdomain host', bad('https://claude.ai.evil.example/x'), false, '/design/url'],
  ['url with http scheme', bad('http://claude.ai/artifact/x'), false, '/design/url'],
  ['design_system_url with a query string', badDs(`${URL_B}?token=abc`), false, '/design/design_system_url'],
  ['design_system_url on a foreign host', badDs('https://evil.example/x'), false, '/design/design_system_url'],
  ['design_system_url with a userinfo trick', badDs('https://claude.ai@evil.example/x'), false, '/design/design_system_url'],
  ['design_system_url with a fragment', badDs(`${URL_B}#x`), false, '/design/design_system_url'],
  ['design_system_url with the http scheme', badDs('http://claude.ai/artifact/x'), false, '/design/design_system_url'],
  ['design_system_url on a look-alike subdomain', badDs('https://claude.ai.evil.example/x'), false, '/design/design_system_url'],
  ['unknown provider figma', { ...both, provider: 'figma' }, false, '/design/provider'],
  ['provider none with a design_system_url', { provider: 'none', design_system_url: URL_B }, false, '/design'],
  ['extra key tokens_file', { ...both, tokens_file: 'tokens.json' }, false, 'tokens_file'],
];

describe('validate-project: design block', () => {
  test('the repo example file validates', () => {
    assert.equal(validate(EXAMPLE).code, 0);
  });

  cases.forEach(([name, design, valid, path], i) => {
    test(`${valid ? 'accepts' : 'rejects'}: ${name}`, () => {
      const r = validateWithDesign(design, `case-${i}`);
      assert.equal(r.code, valid ? 0 : 1, r.output);
      if (!valid) assert.ok(r.output.includes(path), `expected "${path}" in: ${r.output}`);
    });
  });
});
