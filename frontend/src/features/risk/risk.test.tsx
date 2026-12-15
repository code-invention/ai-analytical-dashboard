import { render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';
import { parsePercent } from './RiskSettings';

afterEach(() => vi.unstubAllGlobals());

// Synthetic data only (ADR-008).
const flagged = [
  {
    projectId: 'p1',
    projectName: 'Portal Demo',
    rules: [
      { rule: 'overdue_issues', text: 'More than 20% of the open issues are overdue (30%: 3 of 10).', measuredPercent: 30, thresholdPercent: 20 },
      { rule: 'sprint_completion', text: 'The last closed sprint completed less than 70% of its issues (50%: 5 of 10).', measuredPercent: 50, thresholdPercent: 70 },
    ],
  },
];

interface Opts {
  roles?: string[];
  put?: (body: unknown) => Response;
  thresholds?: () => Response;
  atRisk?: () => Response;
  // The tenant the API answers for; a test changes it to simulate the switch.
  tenant?: { id: string };
  flaggedByTenant?: Record<string, unknown[]>;
}

function open(path: string, opts: Opts = {}) {
  const roles = opts.roles ?? ['management'];
  const tenant = opts.tenant ?? { id: 't' };
  const puts: unknown[] = [];
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (url === '/api/me')
      return Response.json({ userId: 'u1', name: 'Ada', email: 'ada@example.test', activeTenant: { id: tenant.id, name: 'T', roles }, roles, tenants: [] });
    if (url === '/api/auth/csrf') return Response.json({ token: 'csrf' });
    if (url === '/api/settings/risk-thresholds') {
      if (init?.method === 'PUT') {
        const body = JSON.parse(String(init.body));
        puts.push(body);
        return opts.put ? opts.put(body) : Response.json(body);
      }
      return opts.thresholds ? opts.thresholds() : Response.json({ overdueSharePercent: 20, sprintCompletionPercent: 70 });
    }
    if (url === '/api/projects/at-risk' && opts.flaggedByTenant) return Response.json({ projects: opts.flaggedByTenant[tenant.id] ?? [] });
    if (url === '/api/projects/at-risk') return opts.atRisk ? opts.atRisk() : Response.json({ projects: flagged });
    if (url === '/api/dashboards')
      return Response.json([{ id: 'd3', title: 'Management Overview', kind: 'shared', editable: false, prebuilt: true }]);
    if (url === '/api/dashboards/d3') return Response.json({ id: 'd3', title: 'Management Overview', kind: 'shared', editable: false, widgets: [] });
    if (url === '/api/freshness') return Response.json([]);
    return new Response(null, { status: 404 });
  });
  vi.stubGlobal('fetch', fetchMock);
  const router = makeRouter(createMemoryHistory({ initialEntries: [path] }));
  const client = new QueryClient();
  const view = render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  // A tenant switch: the API answers for the new tenant and /api/me names it.
  const switchTo = (id: string) => {
    tenant.id = id;
    client.setQueryData(['me'], {
      userId: 'u1',
      activeTenant: { id, name: 'T', roles },
      roles,
      tenants: [],
    });
  };
  return { puts, view, switchTo, client };
}

it('[REQ-032] the Overview badge names every triggered rule in text', async () => {
  open('/dashboards/overview');
  const section = await screen.findByRole('region', { name: 'Projects at risk' });
  expect(await within(section).findByText('Portal Demo')).toBeInTheDocument();
  expect(within(section).getByText('At risk')).toBeInTheDocument();
  expect(within(section).getByText(/More than 20% of the open issues are overdue/)).toBeInTheDocument();
  expect(within(section).getByText(/completed less than 70%/)).toBeInTheDocument();
});

it('[REQ-032] the Overview says so when no project is at risk', async () => {
  open('/dashboards/overview', { atRisk: () => Response.json({ projects: [] }) });
  expect(await screen.findByText('No project is at risk.')).toBeInTheDocument();
});

it('[REQ-032] a failed at-risk call shows an error with Retry', async () => {
  open('/dashboards/overview', { atRisk: () => new Response(null, { status: 500 }) });
  expect(await screen.findByRole('button', { name: 'Retry' })).toBeInTheDocument();
});

it('[REQ-032] the settings screen shows the stored thresholds and no margin target', async () => {
  open('/settings/risk', { thresholds: () => Response.json({ overdueSharePercent: 25.5, sprintCompletionPercent: 60 }) });
  expect(await screen.findByLabelText(/Overdue issues/)).toHaveValue('25.5');
  expect(screen.getByLabelText(/Sprint completion/)).toHaveValue('60');
  expect(screen.queryByLabelText(/margin/i)).not.toBeInTheDocument();
});

it('[REQ-032] saving sends both values to the API and confirms', async () => {
  const { puts } = open('/settings/risk');
  const overdue = await screen.findByLabelText(/Overdue issues/);
  await userEvent.clear(overdue);
  await userEvent.type(overdue, '35');
  await userEvent.click(screen.getByRole('button', { name: 'Save thresholds' }));
  await waitFor(() => expect(puts).toEqual([{ overdueSharePercent: 35, sprintCompletionPercent: 70 }]));
  expect(await screen.findByText('Thresholds saved.')).toBeInTheDocument();
});

it.each(['0', '101', 'abc', '', '12.345'])('[REQ-032] value "%s" is rejected before any request', async (bad) => {
  const { puts } = open('/settings/risk');
  const field = await screen.findByLabelText(/Sprint completion/);
  await userEvent.clear(field);
  if (bad) await userEvent.type(field, bad);
  await userEvent.click(screen.getByRole('button', { name: 'Save thresholds' }));
  expect(await screen.findByText(/from 1 to 100/)).toBeInTheDocument();
  expect(field).toHaveAttribute('aria-invalid', 'true');
  expect(field).toHaveFocus();
  expect(puts).toEqual([]);
});

it('[REQ-076] a failed check moves focus to the first invalid field', async () => {
  open('/settings/risk');
  const overdue = await screen.findByLabelText(/Overdue issues/);
  await userEvent.clear(overdue);
  await userEvent.clear(screen.getByLabelText(/Sprint completion/));
  await userEvent.click(screen.getByRole('button', { name: 'Save thresholds' }));
  expect(overdue).toHaveFocus();
  expect(overdue).toHaveAccessibleDescription(/from 1 to 100/);
});

it('[REQ-032] a 422 from the server shows the rejection message', async () => {
  open('/settings/risk', { put: () => Response.json({}, { status: 422 }) });
  await screen.findByLabelText(/Overdue issues/);
  await userEvent.click(screen.getByRole('button', { name: 'Save thresholds' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('rejected');
});

it('[REQ-032] a failed load shows an error with Retry', async () => {
  open('/settings/risk', { thresholds: () => new Response(null, { status: 500 }) });
  expect(await screen.findByRole('button', { name: 'Retry' })).toBeInTheDocument();
});

it('[REQ-032] a user without the Management role gets no settings form', async () => {
  open('/settings/risk', { roles: ['admin'] });
  expect(await screen.findByText('Only Management can open this page.')).toBeInTheDocument();
  expect(screen.queryByLabelText(/Overdue issues/)).not.toBeInTheDocument();
});

it('[REQ-076] the settings screen has no axe violations', async () => {
  const { view } = open('/settings/risk');
  await screen.findByLabelText(/Overdue issues/);
  expect((await axe(view.container)).violations).toEqual([]);
});

it('[REQ-076] the Overview with the at-risk badge list has no axe violations', async () => {
  const { view } = open('/dashboards/overview');
  const section = await screen.findByRole('region', { name: 'Projects at risk' });
  await within(section).findByText('At risk');
  expect((await axe(view.container)).violations).toEqual([]);
});

it('[REQ-032] after a tenant switch the settings fields show the new tenant, not the text typed for the old one', async () => {
  const { switchTo } = open('/settings/risk', { tenant: { id: 'tA' } });
  const overdue = await screen.findByLabelText(/Overdue issues/);
  await userEvent.clear(overdue);
  await userEvent.type(overdue, '55');
  switchTo('tB');
  await waitFor(() => expect(screen.getByLabelText(/Overdue issues/)).toHaveValue('20'));
  expect(screen.getByLabelText(/Sprint completion/)).toHaveValue('70');
});

it('[REQ-032] after a tenant switch the Overview shows no project of the old tenant', async () => {
  const { switchTo } = open('/dashboards/overview', {
    tenant: { id: 'tA' },
    flaggedByTenant: { tA: flagged, tB: [] },
  });
  expect(await screen.findByText('Portal Demo')).toBeInTheDocument();
  switchTo('tB');
  expect(await screen.findByText('No project is at risk.')).toBeInTheDocument();
  expect(screen.queryByText('Portal Demo')).not.toBeInTheDocument();
});

it('[REQ-032] a save in flight when the tenant changes invalidates the keys of the tenant it was sent for', async () => {
  let finish: (r: Response) => void = () => {};
  const { switchTo, client } = open('/settings/risk', {
    tenant: { id: 'tA' },
    put: () => new Response(null),
  });
  // The PUT waits until the test lets it finish.
  const inner = fetch as unknown as (u: string, i?: RequestInit) => Promise<Response>;
  vi.stubGlobal('fetch', (u: string, i?: RequestInit) =>
    u === '/api/settings/risk-thresholds' && i?.method === 'PUT' ? new Promise<Response>((r) => (finish = r)) : inner(u, i),
  );
  const invalidated: unknown[] = [];
  const original = client.invalidateQueries.bind(client);
  client.invalidateQueries = ((f: { queryKey?: unknown }) => {
    invalidated.push(f?.queryKey);
    return original(f as never);
  }) as typeof client.invalidateQueries;
  const overdue = await screen.findByLabelText(/Overdue issues/);
  await userEvent.clear(overdue);
  await userEvent.type(overdue, '35');
  await userEvent.click(screen.getByRole('button', { name: 'Save thresholds' }));
  switchTo('tB');
  await waitFor(() => expect(screen.getByLabelText(/Overdue issues/)).toHaveValue('20'));
  finish(Response.json({ overdueSharePercent: 35, sprintCompletionPercent: 70 }));
  await waitFor(() => expect(invalidated.length).toBeGreaterThan(0));
  expect(invalidated.every((k) => (k as string[]).includes('tA'))).toBe(true);
  expect(invalidated.some((k) => (k as string[]).includes('tB'))).toBe(false);
  expect(screen.getByLabelText(/Overdue issues/)).toHaveValue('20');
  expect(screen.queryByText('Thresholds saved.')).not.toBeInTheDocument();
});

it('[REQ-032] parsePercent accepts 1 to 100 with at most two decimals', () => {
  expect([parsePercent('1'), parsePercent('100'), parsePercent('99.99'), parsePercent(' 20 ')]).toEqual([1, 100, 99.99, 20]);
  expect([parsePercent('0.99'), parsePercent('100.01'), parsePercent('-5'), parsePercent('1e2')]).toEqual([null, null, null, null]);
});
