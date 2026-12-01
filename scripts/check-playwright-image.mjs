// AIAD-286: fails when the Playwright image tag in ci.yml differs from @playwright/test in the lockfile.
// Usage: node scripts/check-playwright-image.mjs .github/workflows/ci.yml frontend/package-lock.json
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const IMAGE = /mcr\.microsoft\.com\/playwright:v(\d+\.\d+\.\d+)-noble@sha256:[0-9a-f]{64}/g;

export function checkPlaywrightImage(workflowText, lock) {
  const locked = lock.packages?.['node_modules/@playwright/test']?.version;
  if (!locked) return ['@playwright/test is not in the lockfile'];
  const tags = [...workflowText.matchAll(IMAGE)].map((m) => m[1]);
  if (tags.length === 0) return ['no Playwright image pinned by tag and digest in the workflow'];
  return tags
    .filter((tag) => tag !== locked)
    .map((tag) => `image tag v${tag} differs from @playwright/test ${locked} in the lockfile`);
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [workflow, lockfile] = process.argv.slice(2);
  if (!workflow || !lockfile) {
    console.error('usage: check-playwright-image.mjs <workflow.yml> <package-lock.json>');
    process.exit(2);
  }
  const problems = checkPlaywrightImage(readFileSync(workflow, 'utf8'), JSON.parse(readFileSync(lockfile, 'utf8')));
  if (problems.length > 0) {
    for (const p of problems) console.error(`check-playwright-image: ${p}`);
    process.exit(1);
  }
  console.log('check-playwright-image: image tag matches the lockfile');
}
