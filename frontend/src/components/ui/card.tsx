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
  // A tile before the title, for example a logo (the card pattern of the design system).
  media?: React.ReactNode;
  headingLevel?: 2 | 3 | 4;
  // For example an id and tabIndex so the page can move the focus to the heading.
  headingProps?: Omit<React.ComponentProps<'h2'>, 'className'>;
};

// One title, at most one meta line, actions on the right (the design system allows two).
export function CardHeader({ title, meta, actions, media, headingLevel = 3, headingProps, className, ...props }: CardHeaderProps) {
  const Heading = `h${headingLevel}` as const;
  return (
    <div className={cn('mb-4 flex items-start justify-between gap-4', className)} {...props}>
      <div className="flex min-w-0 items-center gap-3">
        {media}
        <div className="min-w-0">
          <Heading {...headingProps} className="text-heading-3 text-text-primary">
            {title}
          </Heading>
          {meta && <p className="text-caption text-text-muted">{meta}</p>}
        </div>
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  );
}
