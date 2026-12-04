import * as React from 'react';
import { cn } from '@/lib/utils';

// The pulse and its reduced-motion override live in index.css (.skeleton).
export function Skeleton({ className, ...props }: React.ComponentProps<'div'>) {
  return <div aria-hidden="true" className={cn('skeleton rounded-md bg-bg-muted', className)} {...props} />;
}

function Lines({ lines }: { lines: number }) {
  return (
    <div className="flex flex-col gap-2">
      {Array.from({ length: lines }, (_, i) => (
        <Skeleton key={i} className={cn('h-4', i === lines - 1 ? 'w-2/3' : 'w-full')} />
      ))}
    </div>
  );
}

// The container announces the busy state once; the blocks are hidden from assistive technology.
export function SkeletonText({ lines = 3 }: { lines?: number }) {
  return (
    <div aria-busy="true">
      <span className="sr-only">Loading…</span>
      <Lines lines={lines} />
    </div>
  );
}

export function SkeletonCard({ lines = 3 }: { lines?: number }) {
  return (
    <div aria-busy="true" className="rounded-lg border border-border-default bg-bg-surface p-5">
      <span className="sr-only">Loading…</span>
      <Skeleton className="mb-4 h-5 w-1/3" />
      <Lines lines={lines} />
    </div>
  );
}
