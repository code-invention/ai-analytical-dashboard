import type { ReactNode } from 'react';
import { dashboardStrings } from '@/strings';
import { Breadcrumbs } from './Breadcrumbs';
import type { Crumb } from './nav';

interface PageHeaderProps {
  title: string;
  breadcrumbs?: Crumb[];
  meta?: ReactNode;
  // At most one primary button.
  actions?: ReactNode;
}

export function PageHeader({ title, breadcrumbs, meta, actions }: PageHeaderProps) {
  return (
    <div className="mb-6 flex items-start justify-between gap-6">
      <div>
        {breadcrumbs && (
          <div className="mb-1">
            <Breadcrumbs items={breadcrumbs} label={dashboardStrings.crumbLabel} />
          </div>
        )}
        <h1 className="text-heading-1 text-text-primary">{title}</h1>
        {meta && <p className="mt-1 text-body text-text-muted">{meta}</p>}
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  );
}
