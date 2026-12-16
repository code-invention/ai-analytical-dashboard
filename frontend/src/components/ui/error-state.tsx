import { Button } from './button';

type ErrorStateProps = {
  /** What happened. */
  title: string;
  /** The next step for the user. */
  description?: string;
  /** Without it no Retry button is shown. */
  onRetry?: () => void;
  /** The button text; "Retry" by default. */
  retryLabel?: string;
};

export function ErrorState({ title, description, onRetry, retryLabel = 'Retry' }: ErrorStateProps) {
  return (
    <div
      role="alert"
      className="flex items-start justify-between gap-4 rounded-lg border border-error-border bg-error-bg p-4 text-error-fg"
    >
      <div className="flex min-w-0 items-start gap-3">
        <svg viewBox="0 0 24 24" aria-hidden="true" className="mt-0.5 size-4.5 shrink-0 fill-none stroke-current stroke-2">
          <path d="M12 9v4m0 4h.01M10.3 3.9 2.4 17.5A2 2 0 0 0 4.1 20.5h15.8a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
        <div className="min-w-0">
          <p className="text-label">{title}</p>
          {description && <p className="mt-1 text-body">{description}</p>}
        </div>
      </div>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry} className="shrink-0">
          {retryLabel}
        </Button>
      )}
    </div>
  );
}
