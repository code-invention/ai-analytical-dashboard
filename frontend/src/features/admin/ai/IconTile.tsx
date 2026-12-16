import type { ReactNode } from 'react';

// The icon tile next to a dialog title (the dialog pattern of the design system).
export function IconTile({ children }: { children: ReactNode }) {
  return (
    <span aria-hidden="true" className="flex size-9 shrink-0 items-center justify-center rounded-md bg-bg-brand-subtle text-info-fg">
      {children}
    </span>
  );
}
