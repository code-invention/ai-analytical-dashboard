import { useRouterState } from '@tanstack/react-router';
import type { Me } from '@/api/me';
import { FreshnessIndicator } from '@/components/FreshnessIndicator';
import { SignOutButton, SignOutError, useSignOut } from '@/components/SignOutButton';
import { Menu } from '@/components/ui/menu';
import { strings } from '@/strings';
import { Avatar, displayName } from './Avatar';
import { Breadcrumbs } from './Breadcrumbs';
import { crumbsFor } from './nav';

// Same role rule as before the shell: only admin and management read the freshness (REQ-013).
const seesFreshness = (user: Me) => user.roles.includes('admin') || user.roles.includes('management');

export function TopBar({ user }: { user: Me | null }) {
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  const { signOut, failed } = useSignOut();
  return (
    <header className="flex h-14 shrink-0 items-center gap-4 border-b border-border-default bg-bg-surface px-4">
      <div className="flex-1">
        <Breadcrumbs items={crumbsFor(pathname)} />
      </div>
      {user && seesFreshness(user) && <FreshnessIndicator />}
      {user && (
        <Menu
          label={strings.accountMenu}
          footer={failed && <SignOutError />}
          trigger={<Avatar me={user} />}
          header={
            <div className="border-b border-border-subtle px-2 py-2">
              <p className="text-label text-text-primary">{displayName(user)}</p>
              <p className="text-caption capitalize text-text-muted">{user.roles.join(', ')}</p>
            </div>
          }
        >
          <SignOutButton onSignOut={signOut} />
        </Menu>
      )}
    </header>
  );
}
