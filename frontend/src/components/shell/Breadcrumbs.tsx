import { Link } from '@tanstack/react-router';
import { ChevronRight } from 'lucide-react';
import { strings } from '@/strings';
import type { Crumb } from './nav';

export function Breadcrumbs({ items, label = strings.breadcrumbLabel }: { items: Crumb[]; label?: string }) {
  return (
    <nav aria-label={label}>
      <ol className="flex items-center gap-2 text-label text-text-muted">
        {items.map((item, i) => {
          const last = i === items.length - 1;
          return (
            <li key={`${item.label}-${i}`} className="flex items-center gap-2">
              {item.to && !last ? (
                <Link to={item.to} activeOptions={{ exact: true }} className="rounded-xs hover:text-text-primary hover:underline">
                  {item.label}
                </Link>
              ) : (
                <span aria-current={last ? 'page' : undefined} className={last ? 'text-text-primary' : undefined}>
                  {item.label}
                </span>
              )}
              {!last && <ChevronRight aria-hidden="true" className="size-4" strokeWidth={1.75} />}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
