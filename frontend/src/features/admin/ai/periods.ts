import type { Usage } from './api';

export type Bucket = Usage['buckets'][number];

// The window of the usage API.
const COUNT = { day: 30, month: 12 };

// The API sends only the periods with use. The chart shows every period of the window, so that a gap reads as no use.
export function fillPeriods(buckets: Bucket[], granularity: 'day' | 'month', now = new Date()): Bucket[] {
  const byDate = new Map(buckets.map((b) => [b.date, b]));
  const count = COUNT[granularity];
  const today = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), granularity === 'day' ? now.getUTCDate() : 1)).toISOString().slice(0, 10);
  // The window ends at the newest bucket when the server is ahead of this clock (around midnight UTC, or a cached answer).
  const end = new Date(`${buckets.reduce((max, b) => (b.date > max ? b.date : max), today)}T00:00:00Z`);
  return Array.from({ length: count }, (_, i) => {
    const back = count - 1 - i;
    const at =
      granularity === 'day'
        ? Date.UTC(end.getUTCFullYear(), end.getUTCMonth(), end.getUTCDate() - back)
        : Date.UTC(end.getUTCFullYear(), end.getUTCMonth() - back, 1);
    const date = new Date(at).toISOString().slice(0, 10);
    return byDate.get(date) ?? { date, tokens: 0, costUsd: 0 };
  });
}

// The top of the scale: the next 1, 2 or 5 times a power of ten.
export function niceMax(value: number): number {
  if (value <= 0) return 1;
  const power = 10 ** Math.floor(Math.log10(value));
  const factor = [1, 2, 5].find((m) => m * power >= value) ?? 10;
  return factor * power;
}
