import { readdirSync, readFileSync } from 'node:fs';
import { join, relative, sep } from 'node:path';
import { describe, expect, it } from 'vitest';

const HEX = /(?<![&\w])#[0-9a-fA-F]{3,8}\b/;
const COLOUR_FN = /\b(?:rgba?|hsla?)\(/;
const FONT = /font-?family/i;
const ARBITRARY_COLOUR = /-\[#/;
const PX = /\b\d+(?:\.\d+)?px\b/;
const PALETTE =
  /(?<![\w-])(?:bg|text|border|ring-offset|ring|outline|fill|stroke|from|via|to|divide|placeholder|accent|caret|decoration|shadow)-(?:white|black|(?:slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-\d{2,3})(?![\w-])/;

const PATTERNS: Record<string, { re: RegExp; hit: string; miss: string; skip?: string }> = {
  'hex colour': { re: HEX, hit: 'color: #1d4ed8', miss: '<span>&#9888;</span>' },
  'colour function': { re: COLOUR_FN, hit: 'rgba(0, 0, 0, 0.5)', miss: 'var(--text-primary)' },
  'font literal': { re: FONT, hit: "fontFamily: 'Inter'", miss: 'font-sans', skip: join('lib', 'theme.ts') },
  'arbitrary colour': { re: ARBITRARY_COLOUR, hit: 'bg-[#fff]', miss: 'bg-bg-surface' },
  'px value': { re: PX, hit: 'w-[560px]', miss: 'px-2 py-1' },
  'palette class': { re: PALETTE, hit: 'text-slate-700 hover:bg-blue-800', miss: 'whitespace-nowrap text-text-secondary' },
};

function sources(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const path = join(dir, e.name);
    if (e.isDirectory()) return e.name === 'generated' ? [] : sources(path);
    return /\.tsx?$/.test(e.name) && !/\.test\.tsx?$/.test(e.name) ? [path] : [];
  });
}

const SRC = join(import.meta.dirname);
const files = sources(SRC).map((path) => ({ rel: relative(SRC, path).split(sep).join('/'), text: readFileSync(path, 'utf8') }));

describe('design tokens guard', () => {
  it('[REQ-076] scans the source files', () => {
    expect(files.length).toBeGreaterThan(10);
  });

  describe.each(Object.entries(PATTERNS))('%s', (_name, { re, hit, miss, skip }) => {
    it('[REQ-076] matches its sample and ignores the clean sample', () => {
      expect(re.test(hit)).toBe(true);
      expect(re.test(miss)).toBe(false);
    });

    it('[REQ-076] has no match in the source files', () => {
      const offenders = files.filter((f) => f.rel !== (skip ?? '').split(sep).join('/') && re.test(f.text)).map((f) => f.rel);
      expect(offenders).toEqual([]);
    });
  });
});
