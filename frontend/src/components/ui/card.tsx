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
        'rounded-lg border border-border-default bg-bg-surface shadow-card',
        compact ? 'p-4' : 'p-5',
        interactive &&
          'transition-[box-shadow,border-color,transform] hover:border-border-strong hover:shadow-lift motion-safe:hover:-translate-y-0.5',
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
  // `sm` is the quiet title of a widget or a small card: the content leads, not the title.
  size?: 'md' | 'sm';
  // For example an id and tabIndex so the page can move the focus to the heading.
  headingProps?: Omit<React.ComponentProps<'h2'>, 'className'>;
};

// One title, at most one meta line, actions on the right (the design system allows two).
export function CardHeader({ title, meta, actions, media, headingLevel = 3, size = 'md', headingProps, className, ...props }: CardHeaderProps) {
  const Heading = `h${headingLevel}` as const;
  return (
    <div className={cn('mb-4 flex items-start justify-between gap-4', className)} {...props}>
      <div className="flex min-w-0 items-center gap-3">
        {media}
        <div className="min-w-0">
          <Heading {...headingProps} className={cn(size === 'sm' ? 'text-subhead' : 'text-heading-3', 'text-text-primary')}>
            {title}
          </Heading>
          {meta && <p className="mt-0.5 text-caption text-text-muted">{meta}</p>}
        </div>
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  );
}
