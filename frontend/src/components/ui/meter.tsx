import { cn } from '@/lib/utils';

type MeterTone = 'brand' | 'success' | 'warning' | 'error' | 'neutral';

const fill: Record<MeterTone, string> = {
  brand: 'bg-action-primary',
  success: 'bg-success',
  warning: 'bg-warning',
  error: 'bg-error',
  neutral: 'bg-chart-6',
};

type MeterProps = {
  // 0 to 1; a larger value fills the track.
  value: number;
  tone?: MeterTone;
  size?: 'sm' | 'md';
  // Without a label the bar is decoration: the figure next to it carries the meaning.
  label?: string;
  // The text a screen reader gets for the value, for example "62% of the cap".
  valueText?: string;
  className?: string;
};

export function Meter({ value, tone = 'brand', size = 'md', label, valueText, className }: MeterProps) {
  const share = Math.min(Math.max(Number.isFinite(value) ? value : 0, 0), 1);
  return (
    <span
      {...(label
        ? {
            role: 'meter',
            'aria-label': label,
            'aria-valuemin': 0,
            'aria-valuemax': 100,
            'aria-valuenow': Math.round(share * 100),
            'aria-valuetext': valueText,
          }
        : { 'aria-hidden': true })}
      className={cn('block w-full overflow-hidden rounded-full bg-chart-track', size === 'sm' ? 'h-1' : 'h-1.5', className)}
    >
      <span className={cn('block h-full rounded-full', fill[tone])} style={{ width: `${share * 100}%` }} />
    </span>
  );
}
