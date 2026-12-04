import * as React from 'react';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '@/lib/utils';

const alertVariants = cva('flex items-start gap-3 rounded-lg border p-4 text-body', {
  variants: {
    status: {
      info: 'border-info-border bg-info-bg text-info-fg',
      success: 'border-success-border bg-success-bg text-success-fg',
      warning: 'border-warning-border bg-warning-bg text-warning-fg',
      error: 'border-error-border bg-error-bg text-error-fg',
    },
  },
  defaultVariants: { status: 'info' },
});

type AlertProps = Omit<React.ComponentProps<'div'>, 'title'> &
  VariantProps<typeof alertVariants> & {
    title: string;
    icon?: React.ReactNode;
    /** At most one action. */
    action?: React.ReactNode;
  };

export function Alert({ status, title, icon, action, className, children, ...props }: AlertProps) {
  return (
    <div
      role={status === 'error' || status === 'warning' ? 'alert' : 'status'}
      className={cn(alertVariants({ status }), className)}
      {...props}
    >
      {icon && (
        <span aria-hidden="true" className="mt-0.5 shrink-0">
          {icon}
        </span>
      )}
      <div className="min-w-0 flex-1">
        <p className="text-label">{title}</p>
        {children && <div className="mt-1">{children}</div>}
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}
