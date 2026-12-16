import { useRouterState } from '@tanstack/react-router';
import type { Me } from '@/api/me';
import { SignOutButton, SignOutError, useSignOut } from '@/components/SignOutButton';
import { Menu } from '@/components/ui/menu';
import { strings } from '@/strings';
import { Avatar, displayName } from './Avatar';
import { Breadcrumbs } from './Breadcrumbs';
import { CommandPalette } from './CommandPalette';
import { crumbsFor } from './nav';

export function TopBar({ user }: { user: Me | null }) {
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  const { signOut, failed } = useSignOut();
  return (
    // Sticky: the page scrolls under the bar. scroll-padding-top in index.css keeps a focused control below it.
    <header className="sticky top-0 z-10 flex h-14 shrink-0 items-center gap-4 border-b border-border-default bg-glass px-8">
      <div className="min-w-0 flex-1">
        <Breadcrumbs items={crumbsFor(pathname)} />
      </div>
      {user && <CommandPalette user={user} />}
      {user && (
        <Menu
          label={strings.accountMenu}
          footer={failed && <SignOutError />}
          trigger={<Avatar me={user} />}
          header={
            <div className="mb-1 border-b border-border-subtle px-2 pb-2.5 pt-2">
              <p className="truncate text-label text-text-primary">{displayName(user)}</p>
              {user.email && user.name && <p className="truncate text-caption text-text-muted">{user.email}</p>}
              <p className="mt-0.5 text-caption capitalize text-text-muted">{user.roles.join(', ')}</p>
            </div>
          }
        >
          <SignOutButton onSignOut={signOut} />
        </Menu>
      )}
    </header>
  );
}
