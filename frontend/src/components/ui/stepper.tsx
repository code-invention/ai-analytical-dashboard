import { cn } from '@/lib/utils';
import { strings } from '@/strings';

interface StepperProps {
  steps: string[];
  // 1-based index of the current step.
  current: number;
  className?: string;
}

export function Stepper({ steps, current, className }: StepperProps) {
  const name = steps[current - 1] ?? '';
  return (
    <div role="group" aria-label={strings.stepperLabel} className={cn('flex flex-col gap-3', className)}>
      <p className="text-label text-text-secondary">{strings.stepOf(current, steps.length, name)}</p>
      <ol className="flex items-center gap-2">
        {steps.map((step, i) => {
          const n = i + 1;
          const done = n < current;
          const isCurrent = n === current;
          return (
            <li
              key={step}
              aria-current={isCurrent ? 'step' : undefined}
              className={cn(
                'flex items-center gap-2 text-caption',
                isCurrent ? 'text-text-primary' : 'text-text-secondary',
              )}
            >
              <span
                aria-hidden="true"
                className={cn(
                  'flex size-6 items-center justify-center rounded-full border text-caption',
                  done && 'border-success-border bg-success-bg text-success-fg',
                  isCurrent && 'border-action-primary bg-action-primary text-text-on-brand',
                  !done && !isCurrent && 'border-border-default bg-bg-surface',
                )}
              >
                {done ? (
                  <svg viewBox="0 0 24 24" className="size-3.5 fill-none stroke-current stroke-2">
                    <path d="m5 12 5 5 9-10" />
                  </svg>
                ) : (
                  n
                )}
              </span>
              <span className={isCurrent ? 'text-label' : undefined}>{step}</span>
              {done && <span className="sr-only">{strings.stepDone}</span>}
              {n < steps.length && <span aria-hidden="true" className="h-px w-6 bg-border-default" />}
            </li>
          );
        })}
      </ol>
    </div>
  );
}
