import type { ReactNode } from 'react';
import { createRootRoute, Link, Outlet } from '@tanstack/react-router';
import { strings } from '@/strings';

function Shell({ children }: { children: ReactNode }) {
  return (
    <>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:bg-white focus:p-2"
      >
        {strings.skipToContent}
      </a>
      <header className="flex items-center gap-8 border-b border-slate-300 px-6 py-3">
        <span className="text-lg font-semibold">{strings.appName}</span>
        <nav aria-label={strings.navLabel}>
          <ul className="flex gap-4">
            <li>
              <Link to="/" className="rounded px-2 py-1 underline-offset-4 hover:underline">
                {strings.navHome}
              </Link>
            </li>
          </ul>
        </nav>
      </header>
      <main id="main" tabIndex={-1} className="px-6 py-8">
        {children}
      </main>
    </>
  );
}

export const rootRoute = createRootRoute({
  component: () => (
    <Shell>
      <Outlet />
    </Shell>
  ),
});
