import type { ReactNode } from 'react';

interface PageHeaderProps {
  title: string;
  meta?: ReactNode;
  // At most one primary button.
  actions?: ReactNode;
}

export function PageHeader({ title, meta, actions }: PageHeaderProps) {
  return (
    <div className="mb-6 flex items-start justify-between gap-6">
      <div>
        <h1 className="text-heading-1 text-text-primary">{title}</h1>
        {meta && <p className="mt-1 text-body text-text-muted">{meta}</p>}
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  );
}
