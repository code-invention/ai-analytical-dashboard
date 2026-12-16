import type { ReactNode } from 'react';
import { createRootRoute, Navigate, Outlet, useRouterState } from '@tanstack/react-router';
import { hasNoAccess, useMe } from '@/api/me';
import { AppSidebar } from '@/components/shell/AppSidebar';
import { TopBar } from '@/components/shell/TopBar';
import { NoAccessPage } from '@/components/NoAccessPage';
import { ToastProvider } from '@/components/ui/toast';
import { strings } from '@/strings';

function Shell({ children }: { children: ReactNode }) {
  const me = useMe();
  const user = me.data && !hasNoAccess(me.data) ? me.data : null;
  return (
    <ToastProvider>
      <div className="flex min-h-screen">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded-md focus:bg-bg-surface focus:px-3 focus:py-2 focus:text-label focus:shadow-md"
        >
          {strings.skipToContent}
        </a>
        <AppSidebar user={user} />
        <div className="flex min-w-0 flex-1 flex-col bg-page-wash">
          <TopBar user={user} />
          <main id="main" tabIndex={-1} className="mx-auto w-full max-w-360 px-8 pb-16 pt-7 outline-none">
            {children}
          </main>
        </div>
      </div>
    </ToastProvider>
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
