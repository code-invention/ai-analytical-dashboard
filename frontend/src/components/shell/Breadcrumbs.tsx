import { Link } from '@tanstack/react-router';
import { ChevronRight } from 'lucide-react';
import { strings } from '@/strings';
import type { Crumb } from './nav';

export function Breadcrumbs({ items, label = strings.breadcrumbLabel }: { items: Crumb[]; label?: string }) {
  return (
    <nav aria-label={label}>
      <ol className="flex items-center gap-1.5 text-label text-text-muted">
        {items.map((item, i) => {
          const last = i === items.length - 1;
          return (
            <li key={`${item.label}-${i}`} className="flex items-center gap-1.5">
              {item.to && !last ? (
                <Link to={item.to} activeOptions={{ exact: true }} className="rounded-xs px-1 py-0.5 hover:bg-bg-muted hover:text-text-primary">
                  {item.label}
                </Link>
              ) : (
                <span aria-current={last ? 'page' : undefined} className={last ? 'px-1 text-text-primary' : 'px-1'}>
                  {item.label}
                </span>
              )}
              {!last && <ChevronRight aria-hidden="true" className="size-3.5 text-text-disabled" strokeWidth={2} />}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
