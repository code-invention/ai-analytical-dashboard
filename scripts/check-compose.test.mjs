import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { checkCompose } from './check-compose.mjs';

const CLI = join(dirname(fileURLToPath(import.meta.url)), 'check-compose.mjs');

// Synthetic, minimal config in the shape of `docker compose config --format json`.
const good = () => ({
  networks: { proxy: { external: true }, app: { internal: true }, internal: { internal: true }, egress: {} },
  services: {
    web: { restart: 'unless-stopped', deploy: { resources: { limits: { cpus: 0.1, memory: '134217728' } } }, networks: { proxy: null, app: null } },
    api: { restart: 'unless-stopped', deploy: { resources: { limits: { cpus: 0.35, memory: '1342177280' } } }, networks: { app: null, internal: null, egress: null } },
    db: { restart: 'unless-stopped', deploy: { resources: { limits: { cpus: 0.3, memory: '1717986918' } } }, networks: { internal: null } },
    migrate: { restart: 'no', profiles: ['migrate'], deploy: { resources: { limits: { cpus: 0.35, memory: '1342177280' } } }, networks: { internal: null } },
  },
});

const cli = (input) => spawnSync(process.execPath, [CLI], { input, encoding: 'utf8' });

test('[REQ-084] a compliant config has no problems', () => {
  assert.deepEqual(checkCompose(good()), []);
});

test('[REQ-084] a published port fails and names the service', () => {
  const c = good();
  c.services.web.ports = [{ target: 80, published: '8080' }];
  const r = cli(JSON.stringify(c));
  assert.equal(r.status, 1);
  assert.match(r.stderr, /web: publishes a port/);
});

test('[REQ-084] network_mode fails: host opens all ports, service: joins another network', () => {
  const c = good();
  c.services.api.network_mode = 'host';
  delete c.services.api.networks;
  c.services.migrate.network_mode = 'service:web';
  delete c.services.migrate.networks;
  assert.deepEqual(checkCompose(c), [
    'api: uses network_mode "host"; use networks instead',
    'migrate: uses network_mode "service:web"; use networks instead',
  ]);
});

test('[REQ-084] a missing CPU or memory limit fails', () => {
  const c = good();
  delete c.services.api.deploy.resources.limits.cpus;
  c.services.db.deploy = {};
  const p = checkCompose(c);
  assert.ok(p.some((m) => m.startsWith('api: has no CPU limit')));
  assert.ok(p.some((m) => m.startsWith('db: has no CPU limit')));
  assert.ok(p.some((m) => m.startsWith('db: has no memory limit')));
});

test('[REQ-084] a missing restart policy fails; "no" only passes for a one-off profile service', () => {
  const c = good();
  delete c.services.web.restart;
  c.services.api.restart = 'no';
  c.services.db.restart = 'always';
  const p = checkCompose(c);
  assert.ok(p.some((m) => m.startsWith('web: restart policy')));
  assert.ok(p.some((m) => m.startsWith('api: restart policy')));
  assert.ok(p.some((m) => m.startsWith('db: restart policy')));
  assert.ok(!p.some((m) => m.startsWith('migrate:')));
});

test('[REQ-084] restart "no" passes only for a listed one-off service behind a profile', () => {
  const c = good();
  c.services.debug = { ...c.services.migrate, profiles: ['debug'] };
  delete c.services.migrate.profiles;
  const p = checkCompose(c);
  assert.ok(p.some((m) => m.startsWith('debug: restart policy')));
  assert.ok(p.some((m) => m.startsWith('migrate: restart policy')));
});

test('[REQ-084] a service other than web or api on "app" fails', () => {
  const c = good();
  c.services.worker = { ...c.services.db, networks: ['internal', 'app'] };
  assert.deepEqual(checkCompose(c), ['worker: joins network "app"; only web and api may']);
});

test('[REQ-084] db on a non-internal network, or on none, fails', () => {
  const c = good();
  c.services.db.networks = { internal: null, egress: null };
  assert.deepEqual(checkCompose(c), ['db: joins network "egress", which is not internal']);
  delete c.services.db.networks;
  assert.match(checkCompose(c)[0], /^db: joins no network/);
});

test('[REQ-084] db on an external network fails even when it is marked internal', () => {
  const c = good();
  c.networks.edge = { name: 'edge', external: true, internal: true };
  c.services.db.networks = { internal: null, edge: null };
  assert.deepEqual(checkCompose(c), ['db: joins network "edge", which is not internal']);
});

test('[REQ-084] the CLI exits 0 for a good config and 2 for bad input', () => {
  assert.equal(cli(JSON.stringify(good())).status, 0);
  assert.equal(cli('not json').status, 2);
  assert.equal(cli('{}').status, 2);
});
