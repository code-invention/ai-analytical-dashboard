import { Link, useRouterState } from '@tanstack/react-router';
import type { Me } from '@/api/me';
import { TenantSwitch } from '@/components/TenantSwitch';
import { cn } from '@/lib/utils';
import { strings } from '@/strings';
import { Avatar, displayName } from './Avatar';
import { navItems } from './nav';

export function AppSidebar({ user }: { user: Me | null }) {
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  return (
    <aside className="sticky top-0 flex h-screen w-64 shrink-0 flex-col gap-4 border-r border-border-default bg-bg-surface p-3">
      <div className="flex items-center gap-3 px-2 py-1">
        <span
          aria-hidden="true"
          className="flex size-8 items-center justify-center rounded-md bg-action-primary text-label text-text-on-brand"
        >
          A
        </span>
        <span className="text-heading-3 text-text-primary">{strings.appName}</span>
      </div>
      {user && <TenantSwitch me={user} />}
      <nav aria-label={strings.navLabel}>
        <ul className="flex flex-col gap-1">
          {navItems.filter((i) => i.visible?.(user) ?? true).map(({ label, to, icon: Icon, isActive }) => {
            const current = isActive(pathname);
            return (
              <li key={to}>
                <Link
                  to={to}
                  activeOptions={{ exact: true }}
                  aria-current={current ? 'page' : undefined}
                  className={cn(
                    'flex h-9 items-center gap-3 rounded-md px-2 text-body',
                    current
                      ? 'bg-bg-brand-subtle font-medium text-info-fg'
                      : 'text-text-secondary hover:bg-bg-subtle',
                  )}
                >
                  <Icon aria-hidden="true" className="size-5" strokeWidth={1.75} />
                  {label}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
      {user && (
        <div className="mt-auto flex items-center gap-3 border-t border-border-subtle p-2">
          <Avatar me={user} />
          <div className="min-w-0">
            <p className="truncate text-label text-text-primary">{displayName(user)}</p>
            <p className="truncate text-caption capitalize text-text-muted">{user.roles.join(', ')}</p>
          </div>
        </div>
      )}
    </aside>
  );
}
