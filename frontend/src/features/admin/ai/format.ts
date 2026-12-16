const tokens = new Intl.NumberFormat('en-US');
const compact = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 });
const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', minimumFractionDigits: 2, maximumFractionDigits: 4 });
const percent = new Intl.NumberFormat('en-US', { style: 'percent', maximumFractionDigits: 0 });
const dateTime = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Berlin' });
// A bucket date is a UTC day, or the first day of a UTC month.
const period = {
  day: new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }),
  month: new Intl.DateTimeFormat('en-GB', { month: 'long', year: 'numeric', timeZone: 'UTC' }),
};
const tick = {
  day: new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' }),
  month: new Intl.DateTimeFormat('en-GB', { month: 'short', timeZone: 'UTC' }),
};

export const formatTokens = (n: number) => tokens.format(n);
export const formatCompact = (n: number) => compact.format(n);
export const formatUsd = (n: number) => usd.format(n);
export const formatShare = (share: number) => percent.format(share);
export const formatDateTime = (iso: string) => dateTime.format(new Date(iso));
export const formatBucket = (date: string, granularity: 'day' | 'month') => period[granularity].format(new Date(`${date}T00:00:00Z`));
export const formatTick = (date: string, granularity: 'day' | 'month') => tick[granularity].format(new Date(`${date}T00:00:00Z`));
