const tokens = new Intl.NumberFormat('en-US');
const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', minimumFractionDigits: 2, maximumFractionDigits: 4 });
const percent = new Intl.NumberFormat('en-US', { style: 'percent', maximumFractionDigits: 0 });
const dateTime = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Berlin' });

export const formatTokens = (n: number) => tokens.format(n);
export const formatUsd = (n: number) => usd.format(n);
export const formatShare = (share: number) => percent.format(share);
export const formatDateTime = (iso: string) => dateTime.format(new Date(iso));
// A bucket date is a UTC day or month, shown as it is.
export const formatBucket = (date: string, granularity: 'day' | 'month') =>
  granularity === 'month' ? date.slice(0, 7) : date;
