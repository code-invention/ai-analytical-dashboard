import * as React from 'react';
import { cn } from '@/lib/utils';

type CardProps = React.ComponentProps<'div'> & {
  compact?: boolean;
  interactive?: boolean;
};

export function Card({ className, compact = false, interactive = false, ...props }: CardProps) {
  return (
    <div
      className={cn(
        'rounded-lg border border-border-default bg-bg-surface',
        compact ? 'p-4' : 'p-5',
        interactive && 'transition-shadow hover:border-border-strong hover:shadow-sm',
        className,
      )}
      {...props}
    />
  );
}

type CardHeaderProps = Omit<React.ComponentProps<'div'>, 'title'> & {
  title: React.ReactNode;
  meta?: React.ReactNode;
  actions?: React.ReactNode;
  headingLevel?: 2 | 3 | 4;
  // For example an id and tabIndex so the page can move the focus to the heading.
  headingProps?: React.ComponentProps<'h2'>;
};

// One title, at most one meta line, actions on the right (the design system allows two).
export function CardHeader({ title, meta, actions, headingLevel = 3, headingProps, className, ...props }: CardHeaderProps) {
  const Heading = `h${headingLevel}` as const;
  return (
    <div className={cn('mb-4 flex items-start justify-between gap-4', className)} {...props}>
      <div className="min-w-0">
        <Heading {...headingProps} className="text-heading-3 text-text-primary outline-none focus-visible:outline-2">
          {title}
        </Heading>
        {meta && <p className="text-caption text-text-muted">{meta}</p>}
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  );
}
