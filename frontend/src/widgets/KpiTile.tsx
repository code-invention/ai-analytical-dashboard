import { widgetStrings as s } from '@/strings';
import type { QueryResult } from './types';

const format = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 });

export function KpiTile({ data, target }: { data: QueryResult; target?: number | null }) {
  const value = data.rows[0]?.[data.columns.length > 1 ? 1 : 0];
  if (typeof value !== 'number') return <p>{s.noData}</p>;
  // Status is text, never colour alone (REQ-076).
  const status = target == null ? null : value > target ? s.aboveTarget : value < target ? s.belowTarget : s.atTarget;
  return (
    <div>
      <p className="text-3xl font-semibold">{format.format(value)}</p>
      {target != null && (
        <p className="text-sm">
          {s.target}: {format.format(target)} ({status})
        </p>
      )}
    </div>
  );
}
