import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import userEvent from '@testing-library/user-event';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { axe } from 'jest-axe';
import { makeRouter } from '@/router';
import { setCsrfToken } from '@/api/client';

type Role = 'management' | 'admin';

type TestVersion = {
  status: string;
  approvedBy: string | null;
  approvedAt: string | null;
  version: number;
  definitionText: string;
};

const draftVersion: TestVersion & Record<string, unknown> = {
  key: 'utilization',
  version: 1,
  definitionText: 'Billable hours divided by capacity.',
  status: 'draft',
  createdBy: 'u2',
  createdAt: '2026-11-01T10:00:00+00:00',
  approvedBy: null,
  approvedAt: null,
};
const approvedVersion: TestVersion & Record<string, unknown> = {
  ...draftVersion,
  status: 'approved',
  approvedBy: 'Ada',
  approvedAt: '2026-11-26T09:00:00+00:00',
};

function detailOf(version: TestVersion) {
  return {
    key: 'utilization',
    definition_status: version.status,
    version: version.version,
    definitionText: version.definitionText,
    approvedBy: version.approvedBy,
    approvedAt: version.approvedAt,
    latestVersion: version.version,
    pendingDraft: false,
    versions: [version],
  };
}

// The stub keeps one version; an approve call turns it into the approved version.
function stubApi(roles: Role[], options: { approveStatus?: number } = {}) {
  let current = draftVersion;
  const calls: { path: string; method: string; body?: string }[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string, init: RequestInit = {}) => {
      const method = init.method ?? 'GET';
      calls.push({ path, method, body: init.body as string | undefined });
      const reply = (body: unknown, status = 200) => ({
        ok: status < 400,
        status,
        json: async () => body,
      });
      if (path === '/api/me') {
        return reply({
          userId: 'u1',
          activeTenant: { id: 't1', name: 'Tenant One' },
          roles,
          tenants: [{ id: 't1', name: 'Tenant One', roles }],
        });
      }
      if (path === '/api/auth/csrf') return reply({ token: 'tok' });
      if (path === '/api/metrics') {
        return reply([
          { ...detailOf(current), key: 'utilization' },
          { ...detailOf(approvedVersion), key: 'revenue' },
        ]);
      }
      if (path === '/api/metrics/utilization' && method === 'GET') return reply(detailOf(current));
      if (path.endsWith('/approve')) {
        if (options.approveStatus) return reply({}, options.approveStatus);
        current = approvedVersion;
        return reply(approvedVersion);
      }
      if (path.endsWith('/versions')) return reply(draftVersion, 201);
      return reply({}, 404);
    }),
  );
  return calls;
}

async function openUtilization() {
  const router = makeRouter(createMemoryHistory({ initialEntries: ['/metrics'] }));
  const view = render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  await userEvent.click(await screen.findByRole('button', { name: /Utilization/ }));
  const detail = await screen.findByRole('region', { name: 'Utilization' });
  return { view, detail };
}

beforeEach(() => setCsrfToken(null));
afterEach(() => vi.unstubAllGlobals());

describe('metrics screen', () => {
  it('[REQ-020] shows definition, version, status, approver and date for a metric', async () => {
    stubApi(['management']);
    const { detail } = await openUtilization();
    expect(detail).toHaveTextContent('Billable hours divided by capacity.');
    expect(detail).toHaveTextContent('Version1');
    expect(detail).toHaveTextContent('Statusdraft');
    expect(detail).toHaveTextContent('Approved byNone');
  });

  it('[REQ-020] approving a draft as Management shows status approved with name and date', async () => {
    const calls = stubApi(['management']);
    const { detail } = await openUtilization();
    await userEvent.click(screen.getByRole('button', { name: 'Approve' }));
    expect(await screen.findByText('Ada')).toBeInTheDocument();
    expect(detail).toHaveTextContent('Statusapproved');
    expect(detail).toHaveTextContent('Approval date2026-11-26');
    expect(calls).toContainEqual(
      expect.objectContaining({
        path: '/api/metrics/utilization/versions/1/approve',
        method: 'POST',
      }),
    );
    expect(screen.queryByRole('button', { name: 'Approve' })).not.toBeInTheDocument();
  });

  it('[REQ-020] hides Approve from an Admin and lets the Admin create a new draft', async () => {
    const calls = stubApi(['admin']);
    await openUtilization();
    expect(screen.queryByRole('button', { name: 'Approve' })).not.toBeInTheDocument();
    await userEvent.type(screen.getByLabelText('New draft definition'), 'New wording');
    await userEvent.click(screen.getByRole('button', { name: 'Create draft' }));
    await vi.waitFor(() =>
      expect(calls.find((c) => c.path === '/api/metrics/utilization/versions')?.body).toBe(
        JSON.stringify({ definitionText: 'New wording' }),
      ),
    );
  });

  it('[REQ-020] shows an error when the approval conflicts', async () => {
    stubApi(['management'], { approveStatus: 409 });
    await openUtilization();
    await userEvent.click(screen.getByRole('button', { name: 'Approve' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('changed in the meantime');
  });

  it('[REQ-076] has no axe violations', async () => {
    stubApi(['management', 'admin']);
    const { view } = await openUtilization();
    const results = await axe(view.container, {
      rules: { region: { enabled: false } },
    });
    expect(results.violations).toEqual([]);
  });
});
