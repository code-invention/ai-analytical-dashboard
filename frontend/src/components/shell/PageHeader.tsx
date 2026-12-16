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
  // A tile before the title, for example the initials of a client or an IconTile.
  media?: ReactNode;
  // Small parts after the title on the same line, for example a status badge.
  badges?: ReactNode;
}

export function PageHeader({ title, breadcrumbs, meta, actions, media, badges }: PageHeaderProps) {
  return (
    <div className="mb-7 flex items-start justify-between gap-6">
      <div className="flex min-w-0 items-center gap-4">
        {media}
        <div className="min-w-0">
          {breadcrumbs && (
            <div className="mb-1.5 -ml-1">
              <Breadcrumbs items={breadcrumbs} label={dashboardStrings.crumbLabel} />
            </div>
          )}
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <h1 className="text-title text-text-primary">{title}</h1>
            {badges}
          </div>
          {meta && <div className="mt-1 max-w-3xl text-body text-text-secondary">{meta}</div>}
        </div>
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2 pt-0.5">{actions}</div>}
    </div>
  );
}
