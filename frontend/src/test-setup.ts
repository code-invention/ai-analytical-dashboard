import '@testing-library/jest-dom/vitest';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

// jsdom does not load index.css, so every test gets the custom properties of :root and @theme from the file itself.
const css = readFileSync(resolve(import.meta.dirname, 'index.css'), 'utf8');
const blocks = [...css.matchAll(/(?::root|@theme[\w ]*)\s*\{([^}]*)\}/g)].map((m) => m[1]).join('\n');
// Only literal values are installed: the namespace resets and the var(...) references are skipped.
for (const [, name, value] of blocks.matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)) {
  if (value.includes('var(')) continue;
  document.documentElement.style.setProperty(name, value.trim());
}
