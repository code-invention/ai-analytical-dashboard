import * as React from 'react';
import { cn } from '@/lib/utils';

type EmptyStateProps = {
  icon?: React.ReactNode;
  title: string;
  description?: string;
  /** One or two buttons. */
  actions?: React.ReactNode;
  /** For a section of a card. */
  compact?: boolean;
  headingLevel?: 2 | 3 | 4;
};

export function EmptyState({ icon, title, description, actions, compact = false, headingLevel = 3 }: EmptyStateProps) {
  const Heading = `h${headingLevel}` as const;
  return (
    <div
      className={cn(
        'flex flex-col items-center rounded-lg border border-dashed border-border-strong text-center',
        compact ? 'gap-2 p-6' : 'gap-3 p-12',
      )}
    >
      {icon && (
        <div
          aria-hidden="true"
          className="flex size-10 items-center justify-center rounded-md bg-bg-subtle text-text-secondary"
        >
          {icon}
        </div>
      )}
      <Heading className="text-heading-3 text-text-primary">{title}</Heading>
      {description && <p className="max-w-md text-body text-text-secondary">{description}</p>}
      {actions && <div className="mt-2 flex items-center gap-2">{actions}</div>}
    </div>
  );
}
