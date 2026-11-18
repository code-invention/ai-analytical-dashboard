// Gate for `npm audit --json` output (AIAD-248). Fails on every high or critical advisory,
// except GHSA-fc5q-39xc-vjpf (picomatch) until its expiry date. Removal: AIAD-249.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

export const EXCEPTION = {
  id: 'GHSA-fc5q-39xc-vjpf',
  expires: '2026-12-18',
  followUp: 'AIAD-249',
};

const BLOCKING = new Set(['high', 'critical']);

// Advisory IDs that make `name` vulnerable, following string `via` links down to the source advisories.
function sourceAdvisories(vulns, name, seen = new Set()) {
  if (seen.has(name)) return new Set();
  seen.add(name);
  const ids = new Set();
  for (const via of vulns[name]?.via ?? []) {
    if (typeof via === 'string') {
      if (vulns[via]) for (const id of sourceAdvisories(vulns, via, seen)) ids.add(id);
      else ids.add(`unresolved:${via}`);
    } else {
      ids.add(String(via.url ?? via.source ?? 'unknown').replace(/^.*\//, ''));
    }
  }
  return ids;
}

// Returns { ok, blocking, excepted, expired, messages }. Dates are YYYY-MM-DD (UTC).
export function evaluate(audit, today, exception = EXCEPTION) {
  if (!audit || typeof audit !== 'object' || audit.error || !audit.vulnerabilities) {
    return { ok: false, blocking: [], excepted: [], expired: false, messages: ['audit output is missing or reports an error'] };
  }
  const expired = today > exception.expires;
  const blocking = [];
  const excepted = [];
  for (const [name, v] of Object.entries(audit.vulnerabilities)) {
    if (!BLOCKING.has(v.severity)) continue;
    const ids = [...sourceAdvisories(audit.vulnerabilities, name)];
    const onlyException = ids.length > 0 && ids.every((id) => id === exception.id);
    if (onlyException && !expired) excepted.push(name);
    else blocking.push(`${name} (${v.severity}): ${ids.join(', ') || 'no advisory'}`);
  }
  const messages = [];
  if (excepted.length) {
    messages.push(
      `::warning::${exception.id} (picomatch) is excepted until ${exception.expires}; remove it with ${exception.followUp}. Excepted: ${excepted.join(', ')}`,
    );
  }
  if (expired && blocking.some((b) => b.includes(exception.id))) {
    messages.push(`::error::The exception for ${exception.id} expired on ${exception.expires}`);
  }
  for (const b of blocking) messages.push(`::error::${b}`);
  return { ok: blocking.length === 0, blocking, excepted, expired, messages };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const args = process.argv.slice(2);
  const i = args.indexOf('--today');
  const today = i >= 0 ? args[i + 1] : new Date().toISOString().slice(0, 10);
  let audit;
  try {
    audit = JSON.parse(readFileSync(0, 'utf8'));
  } catch {
    audit = null;
  }
  const result = evaluate(audit, today);
  for (const m of result.messages) console.log(m);
  process.exit(result.ok ? 0 : 1);
}
