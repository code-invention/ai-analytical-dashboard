import * as React from 'react';
import { cn } from '@/lib/utils';

// A key cap. `inverse` is for the ink navigation.
export function Kbd({ className, inverse = false, ...props }: React.ComponentProps<'kbd'> & { inverse?: boolean }) {
  return (
    <kbd
      className={cn(
        'inline-flex h-5 min-w-5 items-center justify-center rounded-xs border px-1 font-mono text-overline',
        inverse ? 'border-nav-border bg-nav-raised text-nav-text' : 'border-border-default bg-bg-surface text-text-muted shadow-xs',
        className,
      )}
      {...props}
    />
  );
}
