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
        'relative flex flex-col items-center overflow-hidden rounded-lg border border-dashed border-border-strong text-center',
        compact ? 'gap-2 p-6' : 'gap-3 bg-bg-surface px-12 pb-14 pt-20',
      )}
    >
      {icon && (
        <div aria-hidden="true" className="relative mb-1 flex items-center justify-center">
          {/* Two rings behind the tile: they fade downwards, so they never cross the text. */}
          {!compact && (
            <>
              <span className="absolute size-24 rounded-full border border-border-default mask-fade-b" />
              <span className="absolute size-40 rounded-full border border-border-subtle mask-fade-b" />
            </>
          )}
          <span
            className={cn(
              'relative flex items-center justify-center border border-border-default bg-bg-surface text-text-secondary shadow-sm',
              compact ? 'size-10 rounded-md' : 'size-12 rounded-lg',
            )}
          >
            {icon}
          </span>
        </div>
      )}
      <Heading className={cn('relative text-text-primary', compact ? 'text-subhead' : 'text-heading-3')}>{title}</Heading>
      {description && <p className="relative max-w-md text-body text-text-secondary">{description}</p>}
      {actions && <div className="relative mt-2 flex items-center gap-2">{actions}</div>}
    </div>
  );
}
