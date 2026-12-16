import { columnLabel } from '@/strings';
import { CellContent, NameMark } from './TableCell';
import { EmptyWidget } from './WidgetStates';
import type { QueryResult } from './types';

const numeric = (cell: unknown) => typeof cell === 'number';

export function BasicTable({ data, caption }: { data: QueryResult; caption: string }) {
  if (data.rows.length === 0) return <EmptyWidget />;
  // A column is numeric when every filled cell is a number: it aligns right in the mono font.
  const numericColumns = data.columns.map((_, j) => data.rows.every((r) => r[j] == null || numeric(r[j])));
  return (
    <div className="@container overflow-x-auto rounded-lg border border-border-default">
      <table className="w-full text-left text-body">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr className="bg-bg-subtle">
            {data.columns.map((c, i) => (
              <th
                key={i}
                scope="col"
                className={`h-9.5 px-4 font-mono text-overline uppercase text-text-muted ${numericColumns[i] ? 'text-right' : ''}`}
              >
                {columnLabel(c)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.rows.map((row, i) => (
            <tr key={i} className="h-11 border-t border-border-subtle transition-colors hover:bg-bg-subtle">
              {row.map((cell, j) => (
                <td key={j} className={`px-4 ${numericColumns[j] ? 'text-right font-mono tabular-nums' : ''}`}>
                  {j === 0 && !numericColumns[0] ? (
                    <span className="inline-flex items-center gap-2.5">
                      <NameMark column={data.columns[0]} cell={cell} />
                      {cell ?? ''}
                    </span>
                  ) : (
                    <CellContent column={data.columns[j]} cell={cell} />
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
