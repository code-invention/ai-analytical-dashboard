import * as React from 'react';
import { Slot } from '@radix-ui/react-slot';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '@/lib/utils';

// The colours fade only under the pointer. A button that turns from disabled to enabled, or from one variant to
// another, changes at once: mid-fade its label has too little contrast, and a contrast scan that runs then fails.
const buttonVariants = cva(
  'relative inline-flex items-center justify-center gap-2 rounded-md border border-transparent font-medium hover:transition-colors disabled:cursor-not-allowed disabled:border-transparent disabled:bg-bg-muted disabled:text-text-disabled disabled:shadow-none',
  {
    variants: {
      variant: {
        primary:
          'bg-action-primary text-text-on-brand shadow-brand hover:bg-action-primary-hover active:bg-action-primary-active',
        strong: 'bg-action-strong text-text-inverse shadow-strong hover:bg-action-strong-hover',
        secondary:
          'border-border-default bg-bg-surface text-text-primary shadow-xs hover:border-border-strong hover:bg-bg-subtle',
        outline: 'border-action-primary bg-transparent text-text-link hover:bg-bg-brand-subtle',
        ghost: 'bg-transparent text-text-secondary hover:bg-bg-muted hover:text-text-primary',
        danger: 'bg-error text-text-on-brand shadow-xs hover:bg-error-fg',
        // The quiet danger button of the design system: it opens a confirmation, it does not delete at once.
        'danger-outline': 'border-error-border bg-bg-surface text-error-fg hover:bg-error-bg',
      },
      size: {
        sm: 'h-7 rounded-sm px-2.5 text-label',
        md: 'h-9 px-3.5 text-body',
        lg: 'h-11 px-4.5 text-body-lg',
      },
    },
    defaultVariants: { variant: 'primary', size: 'md' },
  },
);

// `default` stays as an alias of `primary` (and of size `md`) so the existing call sites do not change (AIAD-314).
type Variant = NonNullable<VariantProps<typeof buttonVariants>['variant']> | 'default';
type Size = NonNullable<VariantProps<typeof buttonVariants>['size']> | 'default';

type ButtonProps = Omit<React.ComponentProps<'button'>, 'size'> & {
  variant?: Variant;
  size?: Size;
  loading?: boolean;
  asChild?: boolean;
};

export function Button({
  className,
  variant,
  size,
  loading = false,
  asChild = false,
  disabled,
  children,
  ...props
}: ButtonProps) {
  const resolvedVariant = variant === 'default' ? 'primary' : variant;
  const resolvedSize = size === 'default' ? 'md' : size;
  const classes = cn(buttonVariants({ variant: resolvedVariant, size: resolvedSize }), className);
  if (asChild) {
    return (
      <Slot
        className={classes}
        aria-disabled={disabled || loading || undefined}
        aria-busy={loading || undefined}
        {...props}
        // aria-disabled alone does not stop a link: block the navigation while disabled or loading.
        onClick={(e) => {
          if (disabled || loading) e.preventDefault();
          else (props.onClick as React.MouseEventHandler<HTMLElement> | undefined)?.(e);
        }}
      >
        {children}
      </Slot>
    );
  }
  return (
    <button className={classes} disabled={disabled || loading} aria-busy={loading || undefined} {...props}>
      {/* The label stays in the flow so the button keeps its width. opacity-0, not invisible: visibility:hidden removes the accessible name. */}
      <span className={cn('inline-flex items-center gap-2', loading && 'opacity-0')}>{children}</span>
      {loading && (
        <span
          aria-hidden="true"
          className="absolute size-4 animate-spin rounded-full border-2 border-current border-t-transparent"
        />
      )}
    </button>
  );
}
