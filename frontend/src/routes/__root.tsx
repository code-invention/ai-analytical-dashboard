import type { ReactNode } from 'react';
import { createRootRoute, Link, Navigate, Outlet, useRouterState } from '@tanstack/react-router';
import { hasNoAccess, useMe } from '@/api/me';
import { FreshnessIndicator } from '@/components/FreshnessIndicator';
import { SignOutButton } from '@/components/SignOutButton';
import { NoAccessPage } from '@/components/NoAccessPage';
import { TenantSwitch } from '@/components/TenantSwitch';
import { strings } from '@/strings';

function Shell({ children }: { children: ReactNode }) {
  const me = useMe();
  const user = me.data && !hasNoAccess(me.data) ? me.data : null;
  return (
    <>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:bg-bg-surface focus:p-2"
      >
        {strings.skipToContent}
      </a>
      <header className="flex items-center gap-8 border-b border-border-default px-6 py-3">
        <span className="text-lg font-semibold">{strings.appName}</span>
        <nav aria-label={strings.navLabel}>
          <ul className="flex gap-4">
            <li>
              <Link to="/" className="rounded-xs px-2 py-1 underline-offset-4 hover:underline">
                {strings.navHome}
              </Link>
            </li>
            <li>
              <Link to="/dashboards/overview" className="rounded-xs px-2 py-1 underline-offset-4 hover:underline">
                {strings.navOverview}
              </Link>
            </li>
            <li>
              {/* A plain link: the /dashboards route arrives with AIAD-180, so the typed Link has no target yet. */}
              <a href="/dashboards" className="rounded-xs px-2 py-1 underline-offset-4 hover:underline">
                {strings.navDashboards}
              </a>
            </li>
            <li>
              <Link to="/metrics" className="rounded-xs px-2 py-1 underline-offset-4 hover:underline">
                {strings.navMetrics}
              </Link>
            </li>
            <li>
              <Link to="/chat" className="rounded-xs px-2 py-1 underline-offset-4 hover:underline">
                {strings.navChat}
              </Link>
            </li>
          </ul>
        </nav>
        {user && (user.roles.includes('admin') || user.roles.includes('management')) && <FreshnessIndicator />}
        {user && (
          <div className="ml-auto flex items-center gap-4">
            <TenantSwitch me={user} />
            <SignOutButton />
          </div>
        )}
      </header>
      <main id="main" tabIndex={-1} className="px-6 py-8">
        {children}
      </main>
    </>
  );
}

// No page content until /api/me answers: a 401 there starts the login redirect.
function Gate() {
  const me = useMe();
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  if (me.isPending) return <p role="status">{strings.loading}</p>;
  if (me.isError) return <p role="alert">{strings.loadFailed}</p>;
  // The route may still point at a data page for one render, so never render the Outlet for these users.
  if (hasNoAccess(me.data)) {
    return (
      <>
        {pathname !== '/no-access' && <Navigate to="/no-access" replace />}
        <NoAccessPage />
      </>
    );
  }
  if (pathname === '/no-access') return <Navigate to="/" replace />;
  return <Outlet />;
}

export const rootRoute = createRootRoute({
  component: () => (
    <Shell>
      <Gate />
    </Shell>
  ),
});
