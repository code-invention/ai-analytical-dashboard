import { configure, render, screen, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import userEvent from '@testing-library/user-event';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { axe } from 'jest-axe';
import { makeRouter } from '@/router';
import { setCsrfToken } from '@/api/client';
import { BUSY_HOST_WAIT_MS, warmUpApp } from '@/test-warmup';

configure({ asyncUtilTimeout: BUSY_HOST_WAIT_MS });
warmUpApp('/metrics');

type Role = 'management' | 'admin';

type TestVersion = {
  status: string;
  approvedBy: string | null;
  approverName: string | null;
  approvedAt: string | null;
  version: number;
  definitionText: string;
};

const AUTHOR_ID = '00000000-0000-4000-8000-000000000002';
const APPROVER_ID = '00000000-0000-4000-8000-000000000003';

const draftVersion: TestVersion & Record<string, unknown> = {
  key: 'utilization',
  version: 1,
  definitionText: 'Billable hours divided by capacity.',
  status: 'draft',
  createdBy: AUTHOR_ID,
  createdAt: '2026-11-01T10:00:00+00:00',
  approvedBy: null,
  approverName: null,
  approvedAt: null,
};
const approvedVersion: TestVersion & Record<string, unknown> = {
  ...draftVersion,
  status: 'approved',
  approvedBy: APPROVER_ID,
  approverName: 'Synthetic Approver',
  approvedAt: '2026-11-26T09:00:00+00:00',
};

function detailOf(version: TestVersion) {
  return {
    key: 'utilization',
    definition_status: version.status,
    version: version.version,
    definitionText: version.definitionText,
    approvedBy: version.approvedBy,
    approverName: version.approverName,
    approvedAt: version.approvedAt,
    latestVersion: version.version,
    pendingDraft: false,
    versions: [version],
  };
}

// The stub keeps one version; an approve call turns it into the approved version.
function stubApi(
  roles: Role[],
  options: { approveStatus?: number; listStatus?: number; userId?: string; detail?: object } = {},
) {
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
          userId: options.userId ?? '00000000-0000-4000-8000-000000000001',
          activeTenant: { id: 't1', name: 'Tenant One' },
          roles,
          tenants: [{ id: 't1', name: 'Tenant One', roles }],
        });
      }
      if (path === '/api/auth/csrf') return reply({ token: 'tok' });
      if (path === '/api/metrics') {
        if (options.listStatus) return reply({}, options.listStatus);
        return reply([
          { ...detailOf(current), key: 'utilization' },
          { ...detailOf(approvedVersion), key: 'revenue' },
        ]);
      }
      if (path === '/api/metrics/utilization' && method === 'GET')
        return reply(options.detail ?? detailOf(current));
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
    expect(detail).toHaveTextContent('StatusDraft');
    expect(detail).toHaveTextContent('Approved byNone');
  });

  it('[REQ-020] approving a draft as Management shows status approved and date', async () => {
    const calls = stubApi(['management']);
    const { detail } = await openUtilization();
    await userEvent.click(screen.getByRole('button', { name: 'Approve version' }));
    expect(await screen.findByText('Synthetic Approver')).toBeInTheDocument();
    expect(screen.queryByText(APPROVER_ID)).not.toBeInTheDocument();
    expect(detail).toHaveTextContent('StatusApproved');
    expect(await within(screen.getByRole('row', { name: /Utilization/ })).findByText('Approved')).toBeInTheDocument();
    expect(detail).toHaveTextContent('Approval date2026-11-26');
    expect(calls).toContainEqual(
      expect.objectContaining({
        path: '/api/metrics/utilization/versions/1/approve',
        method: 'POST',
      }),
    );
    expect(screen.queryByRole('button', { name: 'Approve version' })).not.toBeInTheDocument();
  });

  it('[REQ-020] shows Unknown user when the approver has no account, never the ID', async () => {
    stubApi(['management'], { detail: detailOf({ ...approvedVersion, approverName: null }) });
    const { detail } = await openUtilization();
    expect(detail).toHaveTextContent('Approved byUnknown user');
    expect(screen.queryByText(APPROVER_ID)).not.toBeInTheDocument();
  });

  it('[REQ-020] hides Approve from an Admin and lets the Admin create a new draft', async () => {
    const calls = stubApi(['admin']);
    await openUtilization();
    expect(screen.queryByRole('button', { name: 'Approve version' })).not.toBeInTheDocument();
    await userEvent.type(screen.getByLabelText('New draft definition'), 'New wording');
    await userEvent.click(screen.getByRole('button', { name: 'Add draft' }));
    await vi.waitFor(() =>
      expect(calls.find((c) => c.path === '/api/metrics/utilization/versions')?.body).toBe(
        JSON.stringify({ definitionText: 'New wording' }),
      ),
    );
  });

  it('[REQ-020] shows an error when the approval conflicts', async () => {
    stubApi(['management'], { approveStatus: 409 });
    await openUtilization();
    await userEvent.click(screen.getByRole('button', { name: 'Approve version' }));
    expect(await within(await screen.findByRole('main')).findByRole('alert')).toHaveTextContent('changed in the meantime');
  });

  it('[REQ-020] hides Approve from the author of the draft', async () => {
    stubApi(['admin', 'management'], { userId: AUTHOR_ID });
    await openUtilization();
    expect(screen.queryByRole('button', { name: 'Approve version' })).not.toBeInTheDocument();
  });

  it('[REQ-020] shows approved v1 in use beside pending draft v2 and approves v2', async () => {
    const v1 = { ...approvedVersion, version: 1 };
    const v2 = { ...draftVersion, version: 2, definitionText: 'Version two wording.' };
    const calls = stubApi(['management'], {
      detail: {
        ...detailOf(v1),
        latestVersion: 2,
        pendingDraft: true,
        versions: [v2, v1],
      },
    });
    const { detail } = await openUtilization();
    expect(detail).toHaveTextContent('Billable hours divided by capacity.');
    expect(detail).toHaveTextContent('Version1');
    expect(detail).toHaveTextContent('StatusApproved');
    expect(screen.getByRole('heading', { name: 'Pending draft, version 2' })).toBeInTheDocument();
    expect(detail).toHaveTextContent('Version two wording.');
    await userEvent.click(screen.getByRole('button', { name: 'Approve version' }));
    await vi.waitFor(() =>
      expect(calls).toContainEqual(
        expect.objectContaining({ path: '/api/metrics/utilization/versions/2/approve', method: 'POST' }),
      ),
    );
  });

  it('[REQ-020] shows the role message when the list answers 403', async () => {
    stubApi(['management'], { listStatus: 403 });
    render(
      <QueryClientProvider client={new QueryClient()}>
        <RouterProvider router={makeRouter(createMemoryHistory({ initialEntries: ['/metrics'] }))} />
      </QueryClientProvider>,
    );
    expect(await within(await screen.findByRole('main')).findByRole('alert')).toHaveTextContent('Your role does not allow this action.');
  });

  it('[REQ-020] shows the load-failed message when the list answers 500', async () => {
    stubApi(['management'], { listStatus: 500 });
    render(
      <QueryClientProvider client={new QueryClient()}>
        <RouterProvider router={makeRouter(createMemoryHistory({ initialEntries: ['/metrics'] }))} />
      </QueryClientProvider>,
    );
    expect(await within(await screen.findByRole('main')).findByRole('alert')).toHaveTextContent('Could not load the metrics.');
  });

  it('[REQ-076] has no axe violations', async () => {
    stubApi(['management', 'admin']);
    const { view } = await openUtilization();
    const results = await axe(view.container, {
      rules: { region: { enabled: false } },
    });
    expect(results.violations).toEqual([]);
  });

  it('[REQ-019] lists metrics with key, status badge and date, and the filter chips narrow the list', async () => {
    stubApi(['management']);
    render(
      <QueryClientProvider client={new QueryClient()}>
        <RouterProvider router={makeRouter(createMemoryHistory({ initialEntries: ['/metrics'] }))} />
      </QueryClientProvider>,
    );
    expect(await screen.findByText('2 metrics · 1 draft')).toBeInTheDocument();
    const table = screen.getByRole('table');
    expect(table).toHaveTextContent('revenue');
    expect(table).toHaveTextContent('Approved');
    expect(table).toHaveTextContent('2026-11-26');
    await userEvent.click(screen.getByRole('button', { name: 'Draft' }));
    expect(screen.queryByRole('button', { name: /Revenue/ })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Utilization/ })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Approved' }));
    expect(screen.queryByRole('button', { name: /Utilization/ })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Revenue/ })).toBeInTheDocument();
  });

  it('[REQ-019] hides the detail card when the filter removes the selected metric', async () => {
    stubApi(['management']);
    await openUtilization();
    await userEvent.click(screen.getByRole('button', { name: 'Approved' }));
    expect(screen.queryByRole('region', { name: 'Utilization' })).not.toBeInTheDocument();
  });

  it('[REQ-076] selects a row by keyboard and the detail card updates', async () => {
    stubApi(['management']);
    render(
      <QueryClientProvider client={new QueryClient()}>
        <RouterProvider router={makeRouter(createMemoryHistory({ initialEntries: ['/metrics'] }))} />
      </QueryClientProvider>,
    );
    const row = await screen.findByRole('button', { name: /Utilization/ });
    row.focus();
    await userEvent.keyboard('{Enter}');
    expect(row).toHaveAttribute('aria-pressed', 'true');
    expect(await screen.findByRole('region', { name: 'Utilization' })).toBeInTheDocument();
  });
});
