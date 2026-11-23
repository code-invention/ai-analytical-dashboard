import { widgetStrings as s } from '@/strings';
import type { QueryResult } from './types';

export function BasicTable({ data, caption }: { data: QueryResult; caption: string }) {
  if (data.rows.length === 0) return <p>{s.noData}</p>;
  return (
    <table className="w-full text-left text-sm">
      <caption className="sr-only">{caption}</caption>
      <thead>
        <tr>
          {data.columns.map((c, i) => (
            <th key={i} scope="col" className="p-1 font-semibold">
              {c}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {data.rows.map((row, i) => (
          <tr key={i}>
            {row.map((cell, j) => (
              <td key={j} className="p-1">
                {cell ?? ''}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
