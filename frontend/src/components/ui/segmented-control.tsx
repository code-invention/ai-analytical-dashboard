import { cn } from '@/lib/utils';

export type SegmentOption = { value: string; label: string };

type SegmentedControlProps = {
  options: SegmentOption[];
  value: string;
  onChange: (value: string) => void;
  'aria-label': string;
};

// A group of aria-pressed buttons, for example the 30d / 90d / 12m range.
export function SegmentedControl({ options, value, onChange, 'aria-label': label }: SegmentedControlProps) {
  return (
    <div
      role="group"
      aria-label={label}
      className="inline-flex gap-0.5 rounded-md border border-border-default bg-bg-subtle p-0.5"
    >
      {options.map((o) => {
        const pressed = o.value === value;
        return (
          <button
            key={o.value}
            type="button"
            aria-pressed={pressed}
            onClick={() => onChange(o.value)}
            className={cn(
              'h-7 rounded-sm px-3 text-label transition-colors',
              pressed ? 'bg-bg-surface text-text-primary shadow-xs' : 'text-text-secondary hover:text-text-primary',
            )}
          >
            {o.label}
          </button>
        );
      })}
    </div>
  );
}
