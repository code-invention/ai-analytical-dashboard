// Checks the output of `docker compose config --format json` against REQ-084.
// Usage: docker compose --env-file deploy/.env.example -f deploy/compose.yaml --profile '*' config --format json | node scripts/check-compose.mjs
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const APP_SERVICES = ['web', 'api'];
const LONG_RUNNING_RESTART = ['unless-stopped']; // REQ-084 names this policy only.
const ONE_OFF_SERVICES = ['migrate']; // may use restart "no", and only behind a profile

const isSet = (v) => v !== undefined && v !== null && v !== '' && Number(v) !== 0;
const networkNames = (service) =>
  Array.isArray(service.networks) ? service.networks : Object.keys(service.networks ?? {});

export function checkCompose(config) {
  const problems = [];
  const networks = config.networks ?? {};
  for (const [name, service] of Object.entries(config.services ?? {})) {
    const fail = (msg) => problems.push(`${name}: ${msg}`);
    if ((service.ports ?? []).length > 0) fail('publishes a port (use the proxy network instead)');
    // host mode opens every listening port on the VM; service:/container: modes join another
    // service's networks (for example "app") without a networks key, so no rule below sees them.
    if (service.network_mode !== undefined) fail(`uses network_mode "${service.network_mode}"; use networks instead`);
    const limits = service.deploy?.resources?.limits ?? {};
    if (!isSet(limits.cpus)) fail('has no CPU limit (deploy.resources.limits.cpus)');
    if (!isSet(limits.memory)) fail('has no memory limit (deploy.resources.limits.memory)');
    // A listed one-off service behind a profile may use restart "no"; any other service may not.
    const oneOff = ONE_OFF_SERVICES.includes(name) && (service.profiles ?? []).length > 0;
    const allowed = oneOff ? [...LONG_RUNNING_RESTART, 'no'] : LONG_RUNNING_RESTART;
    if (!allowed.includes(service.restart)) {
      fail(`restart policy is ${JSON.stringify(service.restart)}, expected one of ${allowed.join(', ')}`);
    }
    const joined = networkNames(service);
    if (joined.includes('app') && !APP_SERVICES.includes(name)) {
      fail(`joins network "app"; only ${APP_SERVICES.join(' and ')} may`);
    }
    if (name === 'db') {
      for (const net of joined) {
        // Compose never creates an external network, so its "internal" flag has no effect.
        const n = networks[net];
        if (n?.internal !== true || n?.external) fail(`joins network "${net}", which is not internal`);
      }
      if (joined.length === 0) fail('joins no network, so it would use the non-internal default');
    }
  }
  return problems;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  let config;
  try {
    config = JSON.parse(readFileSync(0, 'utf8'));
  } catch (err) {
    console.error(`check-compose: input is not JSON (${err.message})`);
    process.exit(2);
  }
  if (!config.services || Object.keys(config.services).length === 0) {
    console.error('check-compose: no services in the input');
    process.exit(2);
  }
  const problems = checkCompose(config);
  for (const p of problems) console.error(`check-compose: ${p}`);
  if (problems.length > 0) process.exit(1);
  console.log(`check-compose: ${Object.keys(config.services).length} services OK`);
}
