import { Badge } from "@/components/ui/badge";
import { drillStrings as d } from "@/features/dashboards/strings";
import { widgetStrings as s } from "@/strings";
import { EmptyWidget } from "./WidgetStates";
import type { Cell, QueryResult } from "./types";

const format = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });

const signed = new Intl.NumberFormat("en-US", {
  maximumFractionDigits: 2,
  signDisplay: "exceptZero",
});
const percent = new Intl.NumberFormat("en-US", {
  maximumFractionDigits: 1,
  signDisplay: "exceptZero",
});

// Change against the comparison period (REQ-034). The arrow is decoration: the text carries the meaning.
// No metric has a known "good" direction, so the style stays neutral. A zero base gives no percentage.
function changeLine(
  value: number,
  previous: Cell | undefined,
  compareTo: string,
) {
  const period = s.comparePeriods[compareTo] ?? compareTo;
  if (typeof previous !== "number")
    return { arrow: null, text: s.noComparison };
  const delta = value - previous;
  if (delta === 0) return { arrow: "→", text: s.noChange(period) };
  const amount =
    previous === 0
      ? signed.format(delta)
      : `${percent.format((delta / Math.abs(previous)) * 100)}%`;
  return { arrow: delta > 0 ? "↑" : "↓", text: s.change(amount, period) };
}

// Status is a badge with a word, never colour alone (REQ-076).
export function KpiTile({
  data,
  target,
  compareTo,
  onDrill,
}: {
  data: QueryResult;
  target?: number | null;
  compareTo?: string | null;
  onDrill?: () => void;
}) {
  const valueIndex = data.columns.length > 1 ? 1 : 0;
  const value = data.rows[0]?.[valueIndex];
  if (typeof value !== "number") return <EmptyWidget />;
  const status =
    target == null
      ? null
      : value > target
        ? ({
            word: s.gapAbove(format.format(value - target)),
            tone: "success",
          } as const)
        : value < target
          ? ({
              word: s.gapBelow(format.format(target - value)),
              tone: "warning",
            } as const)
          : ({ word: s.atTarget, tone: "neutral" } as const);
  const change = compareTo
    ? changeLine(value, data.compareRows?.[0]?.[valueIndex], compareTo)
    : null;
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-baseline gap-2">
        {onDrill ? (
          <button
            type="button"
            onClick={onDrill}
            className="text-heading-1 tabular-nums underline decoration-dotted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-action-primary"
          >
            {format.format(value)}
            <span className="sr-only">
              {" "}
              {d.showRecords(String(data.columns[valueIndex]))}
            </span>
          </button>
        ) : (
          <p className="text-heading-1 tabular-nums">{format.format(value)}</p>
        )}
        {status && <Badge status={status.tone}>{status.word}</Badge>}
      </div>
      {change && (
        <p className="text-caption text-text-secondary">
          {change.arrow && <span aria-hidden="true">{change.arrow} </span>}
          {change.text}
        </p>
      )}
      <p className="text-caption text-text-muted">
        {data.columns[valueIndex]}
        {target != null && ` · ${s.target}: ${format.format(target)}`}
      </p>
    </div>
  );
}
