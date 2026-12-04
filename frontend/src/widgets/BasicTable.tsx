import { widgetStrings as s } from '@/strings';
import { EmptyWidget } from './WidgetStates';
import type { QueryResult } from './types';

const numeric = (cell: unknown) => typeof cell === 'number';

export function BasicTable({ data, caption }: { data: QueryResult; caption: string }) {
  if (data.rows.length === 0) return <EmptyWidget />;
  // A column is numeric when every filled cell is a number: it aligns right in the mono font.
  const numericColumns = data.columns.map((_, j) => data.rows.every((r) => r[j] == null || numeric(r[j])));
  return (
    <div
      className="overflow-x-auto rounded-lg border border-border-default"
      tabIndex={0}
      role="region"
      aria-label={`${caption} ${s.tableScroll}`}
    >
      <table className="w-full text-left text-body">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr className="bg-bg-subtle">
            {data.columns.map((c, i) => (
              <th
                key={i}
                scope="col"
                className={`h-11 px-4 font-mono text-caption font-medium uppercase text-text-muted ${numericColumns[i] ? 'text-right' : ''}`}
              >
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.rows.map((row, i) => (
            <tr key={i} className="h-11 border-t border-border-subtle hover:bg-bg-subtle">
              {row.map((cell, j) => (
                <td key={j} className={`px-4 ${numericColumns[j] ? 'text-right font-mono tabular-nums' : ''}`}>
                  {cell ?? ''}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
