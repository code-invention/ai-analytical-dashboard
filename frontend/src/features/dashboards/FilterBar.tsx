import { useState, type FormEvent } from 'react';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { SegmentedControl } from '@/components/ui/segmented-control';
import type { ClientSummary } from '@/features/client360/api';
import { ClientSelect } from './ClientSelect';
import { NO_FILTERS, type DashboardFilters } from './useDashboardQuery';
import { filterStrings as s } from './strings';

const input = 'mt-1 block h-9 rounded-md border border-border-control bg-bg-surface px-3';

type Preset = '30d' | '90d' | '12m' | 'custom';
const PRESETS: { value: Preset; label: string }[] = [
  { value: '30d', label: s.preset30 },
  { value: '90d', label: s.preset90 },
  { value: '12m', label: s.preset12m },
  { value: 'custom', label: s.presetCustom },
];

const isoDate = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

// A preset ends today and starts 30 or 90 days, or 12 months, before (local dates, like the date inputs).
function presetRange(preset: Exclude<Preset, 'custom'>, today = new Date()): { from: string; to: string } {
  const start = new Date(today);
  if (preset === '12m') start.setFullYear(start.getFullYear() - 1);
  else start.setDate(start.getDate() - (preset === '30d' ? 30 : 90));
  return { from: isoDate(start), to: isoDate(today) };
}

interface Props {
  onChange: (filters: DashboardFilters) => void;
}

export function FilterBar({ onChange }: Props) {
  const [preset, setPreset] = useState<Preset | ''>('');
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [clients, setClients] = useState<ClientSummary[]>([]);
  // Remounting the select on Clear also empties its search text.
  const [selectKey, setSelectKey] = useState(0);
  const [error, setError] = useState('');

  const pick = (value: string) => {
    const next = value as Preset;
    if (next === preset) {
      setPreset('');
      setFrom('');
      setTo('');
      return;
    }
    setPreset(next);
    if (next !== 'custom') {
      const range = presetRange(next);
      setFrom(range.from);
      setTo(range.to);
    }
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (from && to && from > to) return setError(s.invalidRange);
    setError('');
    onChange({
      dateFrom: from,
      dateTo: to,
      clientIds: clients.map((c) => c.id),
    });
  };

  const clear = () => {
    setPreset('');
    setFrom('');
    setTo('');
    setClients([]);
    setSelectKey((k) => k + 1);
    setError('');
    onChange(NO_FILTERS);
  };

  return (
    <Card compact className="mb-6">
      <form role="search" aria-label={s.label} onSubmit={submit} className="flex flex-wrap items-end gap-4">
        <SegmentedControl aria-label={s.rangeLabel} options={PRESETS} value={preset} onChange={pick} />
        {preset === 'custom' && (
          <>
            <div>
              <label htmlFor="filter-from">{s.dateFrom}</label>
              <input
                id="filter-from"
                type="date"
                aria-invalid={error === s.invalidRange}
                value={from}
                onChange={(e) => setFrom(e.target.value)}
                className={input}
              />
            </div>
            <div>
              <label htmlFor="filter-to">{s.dateTo}</label>
              <input
                id="filter-to"
                type="date"
                aria-invalid={error === s.invalidRange}
                value={to}
                onChange={(e) => setTo(e.target.value)}
                className={input}
              />
            </div>
          </>
        )}
        <ClientSelect key={selectKey} selected={clients} onChange={setClients} />
        <div className="flex gap-2">
          <Button type="button" variant="ghost" size="sm" aria-label={s.clear} onClick={clear}>
            {s.clearShort}
          </Button>
          <Button type="submit" size="sm" aria-label={s.apply}>
            {s.applyShort}
          </Button>
        </div>
        {error && (
          <p role="alert" className="w-full text-error-fg">
            {error}
          </p>
        )}
      </form>
    </Card>
  );
}
