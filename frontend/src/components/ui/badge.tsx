import * as React from 'react';
import { cva } from 'class-variance-authority';
import { cn } from '@/lib/utils';

type Status = 'success' | 'warning' | 'error' | 'info' | 'neutral';

const badgeVariants = cva('inline-flex h-5.5 items-center gap-1.5 border px-2 text-caption font-medium', {
  variants: {
    kind: {
      status: 'rounded-full',
      tag: 'rounded-xs',
      count: 'rounded-full border-transparent bg-action-strong text-text-inverse',
    },
  },
  defaultVariants: { kind: 'status' },
});

const statusClasses: Record<Status, string> = {
  success: 'border-success-border bg-success-bg text-success-fg',
  warning: 'border-warning-border bg-warning-bg text-warning-fg',
  error: 'border-error-border bg-error-bg text-error-fg',
  info: 'border-info-border bg-info-bg text-info-fg',
  neutral: 'border-border-default bg-bg-subtle text-text-secondary',
};

const dotClasses: Record<Status, string> = {
  success: 'bg-success',
  warning: 'bg-warning',
  error: 'bg-error',
  info: 'bg-info',
  neutral: 'bg-text-muted',
};

type BadgeProps = React.ComponentProps<'span'> & {
  kind?: 'status' | 'tag' | 'count';
  status?: Status;
};

// A status badge is always dot + word, so colour never carries the meaning alone.
export function Badge({ className, kind = 'status', status = 'neutral', children, ...props }: BadgeProps) {
  return (
    <span className={cn(badgeVariants({ kind }), kind !== 'count' && statusClasses[status], className)} {...props}>
      {kind === 'status' && <span aria-hidden="true" className={cn('size-1.5 rounded-full', dotClasses[status])} />}
      {children}
    </span>
  );
}
