import { ChartArea, ChartBarDecreasing, ChartLine, ChartPie, Hash, Table2, type LucideIcon } from 'lucide-react';
import type { WidgetSpec } from '@/generated/widget-spec';

const ICONS: Record<WidgetSpec['type'], LucideIcon> = {
  kpi: Hash,
  bar: ChartBarDecreasing,
  line: ChartLine,
  area: ChartArea,
  donut: ChartPie,
  table: Table2,
};

// The form of a widget as an icon. Decoration: the name of the form stands next to it.
export function WidgetTypeIcon({ type, className }: { type: WidgetSpec['type']; className?: string }) {
  const Icon = ICONS[type];
  return <Icon aria-hidden="true" className={className} strokeWidth={1.75} />;
}
