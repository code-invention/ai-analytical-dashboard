import { Link, useRouterState } from '@tanstack/react-router';
import type { Me } from '@/api/me';
import { TenantSwitch } from '@/components/TenantSwitch';
import { cn } from '@/lib/utils';
import { strings } from '@/strings';
import { navItems } from './nav';

export function AppSidebar({ user }: { user: Me | null }) {
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  return (
    <aside className="sticky top-0 flex h-screen w-64 shrink-0 flex-col gap-4 border-r border-border-default bg-bg-surface p-3">
      <div className="px-2 py-1 text-heading-3 text-text-primary">{strings.appName}</div>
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
    </aside>
  );
}
