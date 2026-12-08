import { widgetStrings } from "@/strings";

type Cell = string | number | null;

// Design system table: mono uppercase headers on a subtle band, numbers right-aligned in mono.
export function DataTable({
  caption,
  columns,
  numeric,
  rows,
}: {
  caption: string;
  columns: string[];
  numeric: boolean[];
  rows: Cell[][];
}) {
  if (rows.length === 0)
    return <p className="text-body text-text-muted">{widgetStrings.noData}</p>;
  return (
    <table className="w-full text-left text-body">
      <caption className="sr-only">{caption}</caption>
      <thead>
        <tr className="bg-bg-subtle">
          {columns.map((c, i) => (
            <th
              key={c}
              scope="col"
              className={`px-4 py-2 font-mono text-caption font-medium uppercase text-text-secondary ${numeric[i] ? "text-right" : ""}`}
            >
              {c}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row, i) => (
          <tr key={i} className="border-t border-border-default">
            {row.map((cell, j) => (
              <td
                key={j}
                className={`px-4 py-3 ${numeric[j] ? "text-right font-mono tabular-nums" : "text-text-primary"}`}
              >
                {cell ?? ""}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
