import { Link } from '@tanstack/react-router';
import { drillStrings as s } from '@/features/dashboards/strings';
import { rowKey, type QueryResult } from './types';

// What a widget needs to open the drill-down panel; `selected` is null for a KPI (no dimension).
export interface Drill {
  // `label` is the name that the widget shows for the selected value.
  onSelect: (selected: string | null, label?: string) => void;
  // True when the widget groups by client: each value then also links to Client 360.
  clientDimension: boolean;
}

const focus = 'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-action-primary';

export function ClientLink({ id, label }: { id: string; label: string }) {
  return (
    <Link
      to="/clients/$id"
      params={{ id }}
      aria-label={s.openClient(label)}
      className={`text-text-link underline ${focus}`}
    >
      {s.clientLink}
    </Link>
  );
}

// Keyboard and screen reader path to the values of a chart: the chart itself reacts to the mouse only.
export function DrillValues({ data, drill }: { data: QueryResult; drill: Drill }) {
  return (
    // Hidden until a button has focus, so the widget layout does not change for mouse users.
    <ul
      aria-label={s.valuesLabel}
      className="sr-only focus-within:not-sr-only focus-within:mt-2 focus-within:flex focus-within:flex-wrap focus-within:gap-2"
    >
      {data.rows.map((row, i) => {
        const key = rowKey(data, i);
        if (key === undefined) return null;
        const label = String(row[0] ?? key);
        return (
          <li key={i} className="flex items-center gap-1">
            <button
              type="button"
              data-drill-value={key}
              aria-label={s.showRecords(label)}
              onClick={() => drill.onSelect(key, label)}
              className={`rounded-md border border-border-default px-2 py-1 text-caption hover:bg-bg-subtle ${focus}`}
            >
              {label}
            </button>
            {drill.clientDimension && <ClientLink id={key} label={label} />}
          </li>
        );
      })}
    </ul>
  );
}
