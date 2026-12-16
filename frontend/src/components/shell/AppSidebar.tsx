import { useId } from 'react';
import { Link, useRouterState } from '@tanstack/react-router';
import type { Me } from '@/api/me';
import { TenantSwitch } from '@/components/TenantSwitch';
import { cn } from '@/lib/utils';
import { strings } from '@/strings';
import { navGroups, navItems, type NavItem } from './nav';

function NavGroup({ label, items, pathname }: { label: string; items: NavItem[]; pathname: string }) {
  const labelId = useId();
  return (
    <div>
      <p id={labelId} className="mb-1.5 px-2.5 font-mono text-overline uppercase text-nav-muted">
        {label}
      </p>
      <ul aria-labelledby={labelId} className="flex flex-col gap-0.5">
        {items.map(({ label: text, to, icon: Icon, isActive }) => {
          const current = isActive(pathname);
          return (
            <li key={to}>
              <Link
                to={to}
                activeOptions={{ exact: true }}
                aria-current={current ? 'page' : undefined}
                className={cn(
                  'group relative flex h-9 items-center gap-3 rounded-md px-2.5 text-body outline-offset-0 transition-colors',
                  current
                    ? 'bg-nav-active font-medium text-nav-strong shadow-strong'
                    : 'text-nav-text hover:bg-nav-hover hover:text-nav-strong',
                )}
              >
                {/* The marker of the current page: a short brand line at the left edge of the sidebar. */}
                {current && <span aria-hidden="true" className="absolute -left-3 h-5 w-1 rounded-r-full bg-nav-accent" />}
                <Icon
                  aria-hidden="true"
                  className={cn('size-4.5 shrink-0', current ? 'text-nav-accent' : 'text-nav-muted group-hover:text-nav-text')}
                  strokeWidth={1.75}
                />
                <span className="truncate">{text}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export function AppSidebar({ user }: { user: Me | null }) {
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  const visible = navItems.filter((i) => i.visible?.(user) ?? true);
  const groups = navGroups
    .map((g) => ({ ...g, items: visible.filter((i) => i.group === g.id) }))
    .filter((g) => g.items.length > 0);
  return (
    // The ink column runs the full height of the page; its content stays in view while the page scrolls.
    <aside className="w-64 shrink-0 bg-ink-950 text-nav-text">
      <div className="sticky top-0 flex h-screen flex-col bg-ink-glow">
        <div className="flex h-14 shrink-0 items-center border-b border-nav-border px-5">
          <span className="truncate text-subhead text-nav-strong">{strings.appName}</span>
        </div>
        {user && (
          <div className="px-3 pt-3">
            <TenantSwitch me={user} />
          </div>
        )}
        <nav aria-label={strings.navLabel} className="flex min-h-0 flex-1 flex-col gap-6 overflow-y-auto px-3 py-5">
          {groups.map((g) => (
            <NavGroup key={g.id} label={g.label} items={g.items} pathname={pathname} />
          ))}
        </nav>
      </div>
    </aside>
  );
}
