import { useState, type FormEvent } from 'react';
import { Button } from '@/components/ui/button';
import { NO_FILTERS, type DashboardFilters } from './useDashboardQuery';
import { filterStrings as s } from './strings';

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const input = 'mt-1 block h-9 rounded-md border border-border-control bg-bg-surface px-3';

interface Props {
  onChange: (filters: DashboardFilters) => void;
}

export function FilterBar({ onChange }: Props) {
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [clients, setClients] = useState('');
  const [error, setError] = useState('');

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const clientIds = clients
      .split(',')
      .map((c) => c.trim())
      .filter(Boolean);
    if (from && to && from > to) return setError(s.invalidRange);
    if (!clientIds.every((c) => UUID.test(c))) return setError(s.invalidClients);
    setError('');
    onChange({ dateFrom: from, dateTo: to, clientIds });
  };

  const clear = () => {
    setFrom('');
    setTo('');
    setClients('');
    setError('');
    onChange(NO_FILTERS);
  };

  return (
    <form
      role="search"
      aria-label={s.label}
      onSubmit={submit}
      className="mb-6 flex flex-wrap items-end gap-4 rounded-lg border border-border-default bg-bg-surface p-4"
    >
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
      <div className="min-w-64 flex-1">
        <label htmlFor="filter-clients">{s.clients}</label>
        <input
          id="filter-clients"
          value={clients}
          aria-describedby="filter-clients-hint"
          aria-invalid={error === s.invalidClients}
          onChange={(e) => setClients(e.target.value)}
          className={`${input} w-full font-mono`}
        />
        <p id="filter-clients-hint" className="mt-1 text-caption text-text-muted">
          {s.clientsHint}
        </p>
      </div>
      <div className="flex gap-2">
        <Button type="submit">{s.apply}</Button>
        <Button type="button" variant="outline" onClick={clear}>
          {s.clear}
        </Button>
      </div>
      {error && (
        <p role="alert" className="w-full text-error-fg">
          {error}
        </p>
      )}
    </form>
  );
}
