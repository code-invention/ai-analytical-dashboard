import {
  Activity,
  CalendarOff,
  Clock,
  Database,
  FolderKanban,
  Handshake,
  Layers,
  ListChecks,
  Percent,
  Sparkles,
  type LucideIcon,
} from 'lucide-react';
import { IconTile, type Tone } from '@/components/ui/icon-tile';

// What a figure measures, as a small tile before its name: one icon and one tone per metric on every page.
const METRIC_MARKS: Record<string, { icon: LucideIcon; tone: Tone }> = {
  hours: { icon: Clock, tone: 'brand' },
  billable_ratio: { icon: Percent, tone: 'teal' },
  absence_days: { icon: CalendarOff, tone: 'sky' },
  notion_projects: { icon: FolderKanban, tone: 'lime' },
  pipeline: { icon: Handshake, tone: 'violet' },
  open_deals: { icon: Handshake, tone: 'violet' },
  open_deal_value: { icon: Handshake, tone: 'violet' },
  deals_by_status: { icon: Handshake, tone: 'violet' },
  delivery_health: { icon: Activity, tone: 'orange' },
  open_tasks: { icon: ListChecks, tone: 'pink' },
  overdue_tasks: { icon: ListChecks, tone: 'pink' },
  task_status: { icon: ListChecks, tone: 'pink' },
  project_overview: { icon: Layers, tone: 'neutral' },
};
// A widget on an uploaded file, or a metric without its own mark.
const DATASET_MARK = { icon: Database, tone: 'neutral' as Tone };
// A widget on a query of the AI: no metric colour, because it is not an approved metric.
const AI_QUERY_MARK = { icon: Sparkles, tone: 'neutral' as Tone };

export function MetricMark({
  metric,
  aiQuery = false,
  size = 'sm',
}: {
  metric?: string | null;
  aiQuery?: boolean;
  size?: 'sm' | 'md';
}) {
  const { icon: Icon, tone } = aiQuery ? AI_QUERY_MARK : (metric && METRIC_MARKS[metric]) || DATASET_MARK;
  return (
    <IconTile tone={tone} size={size}>
      <Icon strokeWidth={1.75} />
    </IconTile>
  );
}
