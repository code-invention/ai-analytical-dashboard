import { useState } from 'react';
import { CalendarDays } from 'lucide-react';
import { SegmentedControl } from '@/components/ui/segmented-control';
import type { ClientSummary } from '@/features/client360/api';
import { ClientSelect } from './ClientSelect';
import type { DashboardFilters } from './useDashboardQuery';
import { filterStrings as s } from './strings';

const input =
  'h-8 rounded-md border border-border-control bg-bg-surface px-2 font-mono text-caption text-text-primary shadow-xs focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-action-primary';

type Preset = 'today' | 'week' | 'month' | 'year';
type Period = Preset | 'all' | 'custom';
const PERIODS: { value: Period; label: string }[] = [
  { value: 'today', label: s.periodToday },
  { value: 'week', label: s.periodWeek },
  { value: 'month', label: s.periodMonth },
  { value: 'year', label: s.periodYear },
  { value: 'all', label: s.periodAll },
  { value: 'custom', label: s.periodCustom },
];

interface Range {
  from: string;
  to: string;
}
const NO_RANGE: Range = { from: '', to: '' };

const isoDate = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

// The calendar period that holds today, first day to last day (local dates, like the date inputs).
// A week starts on Monday.
export function periodRange(period: Preset, today = new Date()): Range {
  const year = today.getFullYear();
  const month = today.getMonth();
  if (period === 'today') return { from: isoDate(today), to: isoDate(today) };
  if (period === 'week') {
    const monday = today.getDate() - ((today.getDay() + 6) % 7);
    return { from: isoDate(new Date(year, month, monday)), to: isoDate(new Date(year, month, monday + 6)) };
  }
  if (period === 'month') return { from: isoDate(new Date(year, month, 1)), to: isoDate(new Date(year, month + 1, 0)) };
  return { from: `${year}-01-01`, to: `${year}-12-31` };
}

const dayFormat = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
// An ISO date reads as a local date: `new Date('2026-12-01')` is UTC and can show the day before.
const showDay = (iso: string) => {
  const [y, m, d] = iso.split('-').map(Number);
  return dayFormat.format(new Date(y, m - 1, d));
};
export const rangeText = ({ from, to }: Range) => (from === to ? showDay(from) : `${showDay(from)} – ${showDay(to)}`);

interface Props {
  onChange: (filters: DashboardFilters) => void;
  // False on a dashboard without client data: the client filter does not show.
  clients?: boolean;
}

// One toolbar row: a click on a period applies it at once (design system, dashboard template).
export function FilterBar({ onChange, clients: withClients = true }: Props) {
  const [period, setPeriod] = useState<Period>('all');
  // The range in force; the custom inputs can hold a range that is not valid yet.
  const [range, setRange] = useState(NO_RANGE);
  const [custom, setCustom] = useState(NO_RANGE);
  const [picked, setPicked] = useState<ClientSummary[]>([]);
  const reversed = period === 'custom' && !!custom.from && !!custom.to && custom.from > custom.to;

  const apply = (next: Range, selected: ClientSummary[]) => {
    setRange(next);
    onChange({ dateFrom: next.from, dateTo: next.to, clientIds: selected.map((c) => c.id) });
  };

  const pick = (value: string) => {
    const next = value as Period;
    if (next === period) return;
    setPeriod(next);
    // Custom starts with the range in force, so the data does not change until a date changes.
    if (next === 'custom') setCustom(range);
    else apply(next === 'all' ? NO_RANGE : periodRange(next), picked);
  };

  const setDate = (key: keyof Range, value: string) => {
    const next = { ...custom, [key]: value };
    setCustom(next);
    // A reversed range is not applied: the dashboard keeps the last valid range and the alert says why.
    if (!(next.from && next.to && next.from > next.to)) apply(next, picked);
  };

  return (
    <div
      role="search"
      aria-label={s.label}
      className={`mb-6 flex flex-wrap gap-x-4 gap-y-3 ${withClients ? 'items-start' : 'items-center'}`}
    >
      <SegmentedControl aria-label={s.rangeLabel} options={PERIODS} value={period} onChange={pick} />
      {period === 'custom' && (
        <div className="flex h-8 items-center gap-2 text-label text-text-secondary">
          <label htmlFor="filter-from">{s.dateFrom}</label>
          <input
            id="filter-from"
            type="date"
            aria-invalid={reversed}
            value={custom.from}
            onChange={(e) => setDate('from', e.target.value)}
            className={input}
          />
          <label htmlFor="filter-to">{s.dateTo}</label>
          <input
            id="filter-to"
            type="date"
            aria-invalid={reversed}
            value={custom.to}
            onChange={(e) => setDate('to', e.target.value)}
            className={input}
          />
        </div>
      )}
      {period !== 'custom' && period !== 'all' && (
        <p className="flex h-8 items-center gap-2 font-mono text-caption text-text-secondary">
          <CalendarDays aria-hidden="true" className="size-4 text-text-muted" strokeWidth={1.75} />
          {rangeText(range)}
        </p>
      )}
      {withClients && (
        <ClientSelect
          selected={picked}
          onChange={(selected) => {
            setPicked(selected);
            apply(range, selected);
          }}
        />
      )}
      {reversed && (
        <p role="alert" className="w-full text-error-fg">
          {s.invalidRange}
        </p>
      )}
    </div>
  );
}
