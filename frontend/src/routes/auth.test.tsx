import { render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import userEvent from '@testing-library/user-event';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { axe } from 'jest-axe';
import { makeRouter } from '@/router';
import { setCsrfToken } from '@/api/client';

const assign = vi.fn();
const tenants = [
  { id: 't1', name: 'Tenant One', roles: ['management'] },
  { id: 't2', name: 'Tenant Two', roles: ['admin'] },
];
const meFor = (id: string, list = tenants) => ({
  userId: 'u1',
  activeTenant: list.find((t) => t.id === id)!,
  roles: ['management'],
  tenants: list,
});

function json(status: number, body: unknown = {}) {
  return { ok: status < 400, status, json: async () => body };
}

type Call = [string, RequestInit | undefined];

function renderApp(path = '/') {
  const router = makeRouter(createMemoryHistory({ initialEntries: [path] }));
  const view = render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return { ...view, router };
}

beforeEach(() => {
  setCsrfToken(null);
  assign.mockReset();
  vi.stubGlobal('location', { pathname: '/', search: '', assign });
});
afterEach(() => vi.unstubAllGlobals());

describe('login and no access', () => {
  it('[REQ-050] redirects to the login URL when /api/me answers 401', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => json(401)));
    renderApp('/');
    await waitFor(() => expect(assign).toHaveBeenCalledWith('/api/auth/login?returnTo=%2F'));
    expect(screen.queryByRole('heading', { level: 1 })).not.toBeInTheDocument();
  });

  it('[REQ-052] shows the no-access page and no data for a user in no group', async () => {
    const fetchMock = vi.fn(async (path: string) => (path === '/api/me' ? json(200, { access: 'none' }) : json(403)));
    vi.stubGlobal('fetch', fetchMock);
    const { container, router } = renderApp('/');
    expect(await screen.findByRole('heading', { level: 1, name: 'No access' })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/no-access');
    expect(screen.queryByRole('button', { name: 'Sign out' })).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.map((c) => c[0])).toEqual(['/api/me']);
    expect((await axe(container, { rules: { region: { enabled: false } } })).violations).toEqual([]);
  });

  it('[REQ-052] leaves the no-access page for a user who has a role', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => json(200, meFor('t1', tenants.slice(0, 1)))));
    const { router } = renderApp('/no-access');
    await waitFor(() => expect(router.state.location.pathname).toBe('/'));
  });

  it('[REQ-054] has no route for the inactive roles', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => json(200, meFor('t1', tenants.slice(0, 1)))));
    const { router } = renderApp('/');
    await screen.findByRole('heading', { level: 1 });
    const paths = Object.keys(router.routesByPath);
    expect(paths.some((p) => !['/clients', '/clients/$id', '/admin/mapping/clients', '/admin/data-sources/$source/review-clients'].includes(p) && /employee|team-lead|client/i.test(p))).toBe(false);
  });
});

describe('failures', () => {
  it('[REQ-050] shows an alert when /api/me fails with a server error', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => json(503)));
    renderApp();
    expect(await within(await screen.findByRole('main')).findByRole('alert')).toHaveTextContent('Could not load your account');
    expect(assign).not.toHaveBeenCalled();
  });

  it('[REQ-052] links the no-access page to a new sign-in', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => json(200, { access: 'none' })));
    renderApp();
    const link = await screen.findByRole('link', { name: 'Sign in again' });
    expect(link).toHaveAttribute('href', '/api/auth/login?returnTo=%2F');
  });

  it.each([
    ['a server error', () => json(500)],
    ['a network error', () => Promise.reject(new TypeError('network'))],
  ])('[REQ-050] stays on the page with an alert when sign-out fails with %s', async (_name, failure) => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (path: string) => {
        if (path === '/api/me') return json(200, meFor('t1', tenants.slice(0, 1)));
        if (path === '/api/auth/csrf') return json(200, { token: 'tok-1' });
        return failure();
      }),
    );
    renderApp();
    const user = userEvent.setup();
    await user.click(await screen.findByRole('button', { name: 'Account menu' }));
    await user.click(await screen.findByRole('menuitem', { name: 'Sign out' }));
    expect(await within(screen.getByRole('banner')).findByRole('alert')).toHaveTextContent('Could not sign out');
    expect(assign).not.toHaveBeenCalled();
  });
});

describe('tenant switch and sign out', () => {
  it('[REQ-051] shows a single tenant as text without a switch', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => json(200, meFor('t1', tenants.slice(0, 1)))));
    renderApp();
    expect((await screen.findAllByText('Tenant One')).length).toBeGreaterThan(0);
    expect(screen.queryByRole('combobox')).not.toBeInTheDocument();
  });

  it('[REQ-051] switches the tenant for a two-tenant user, sends the CSRF token and reloads data', async () => {
    const calls: Call[] = [];
    vi.stubGlobal(
      'fetch',
      vi.fn(async (path: string, init?: RequestInit) => {
        calls.push([path, init]);
        if (path === '/api/me') return json(200, meFor('t1'));
        if (path === '/api/auth/csrf') return json(200, { token: 'tok-1' });
        if (path === '/api/me/active-tenant') return json(200, { ...meFor('t2'), csrfToken: 'tok-2' });
        return json(200);
      }),
    );
    renderApp();
    const select = await screen.findByRole('combobox', { name: 'Tenant' });
    expect(select).toHaveValue('t1');
    await userEvent.setup().selectOptions(select, 'Tenant Two');
    await waitFor(() => expect(screen.getByRole('combobox', { name: 'Tenant' })).toHaveValue('t2'));
    const put = calls.find(([p]) => p === '/api/me/active-tenant')!;
    expect(new Headers(put[1]?.headers).get('X-CSRF-Token')).toBe('tok-1');
    expect(put[1]?.body).toBe(JSON.stringify({ tenantId: 't2' }));
    await waitFor(() => expect(calls.filter(([p]) => p === '/health').length).toBeGreaterThan(1));
  });

  it('[REQ-051] keeps the old tenant and shows an error when the switch is refused', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (path: string) => {
        if (path === '/api/me') return json(200, meFor('t1'));
        if (path === '/api/auth/csrf') return json(200, { token: 'tok-1' });
        if (path === '/api/me/active-tenant') return json(403);
        return json(200);
      }),
    );
    renderApp();
    await userEvent.setup().selectOptions(await screen.findByRole('combobox', { name: 'Tenant' }), 'Tenant Two');
    expect(await within(screen.getByRole('banner')).findByRole('alert')).toHaveTextContent('Could not switch the tenant.');
    expect(screen.getByRole('combobox', { name: 'Tenant' })).toHaveValue('t1');
  });

  it('[REQ-050] ends the session with a CSRF-protected POST and reloads the app on sign out', async () => {
    const calls: Call[] = [];
    vi.stubGlobal(
      'fetch',
      vi.fn(async (path: string, init?: RequestInit) => {
        calls.push([path, init]);
        if (path === '/api/me') return json(200, meFor('t1', tenants.slice(0, 1)));
        if (path === '/api/auth/csrf') return json(200, { token: 'tok-1' });
        return json(204);
      }),
    );
    renderApp();
    const user = userEvent.setup();
    await user.click(await screen.findByRole('button', { name: 'Account menu' }));
    await user.click(await screen.findByRole('menuitem', { name: 'Sign out' }));
    await waitFor(() => expect(assign).toHaveBeenCalledWith('/'));
    const post = calls.find(([p]) => p === '/api/auth/logout')!;
    expect(post[1]?.method).toBe('POST');
    expect(new Headers(post[1]?.headers).get('X-CSRF-Token')).toBe('tok-1');
  });
});
