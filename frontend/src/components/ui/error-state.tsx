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
      <div>
        <p className="text-label">{title}</p>
        {description && <p className="mt-1 text-body">{description}</p>}
      </div>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          {retryLabel}
        </Button>
      )}
    </div>
  );
}
