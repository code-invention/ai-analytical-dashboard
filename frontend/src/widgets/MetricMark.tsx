import { Activity, Clock, Database, Handshake, Percent, type LucideIcon } from 'lucide-react';
import { IconTile, type Tone } from '@/components/ui/icon-tile';

// What a figure measures, as a small tile before its name: one icon and one tone per metric on every page.
const METRIC_MARKS: Record<string, { icon: LucideIcon; tone: Tone }> = {
  hours: { icon: Clock, tone: 'brand' },
  billable_ratio: { icon: Percent, tone: 'teal' },
  pipeline: { icon: Handshake, tone: 'violet' },
  delivery_health: { icon: Activity, tone: 'orange' },
};
// A widget on an uploaded file, or a metric without its own mark.
const DATASET_MARK = { icon: Database, tone: 'neutral' as Tone };

export function MetricMark({ metric, size = 'sm' }: { metric?: string | null; size?: 'sm' | 'md' }) {
  const { icon: Icon, tone } = (metric && METRIC_MARKS[metric]) || DATASET_MARK;
  return (
    <IconTile tone={tone} size={size}>
      <Icon strokeWidth={1.75} />
    </IconTile>
  );
}
