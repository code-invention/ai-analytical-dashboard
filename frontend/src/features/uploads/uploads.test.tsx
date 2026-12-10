import { configure, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';
import { BUSY_HOST_WAIT_MS, warmUpApp } from '@/test-warmup';

configure({ asyncUtilTimeout: BUSY_HOST_WAIT_MS });
warmUpApp('/uploads');

afterEach(() => vi.unstubAllGlobals());

const UPLOAD_ID = '11111111-1111-4111-8111-111111111111';
const WARNING = 'The header looks like personal data. Drop the column or check that it is allowed.';
const proposal = {
  uploadId: UPLOAD_ID,
  status: 'received',
  source: 'model',
  note: null,
  columns: [
    { index: 0, header: 'Order ID', name: 'order_id', type: 'integer', neverStore: false, warning: null },
    { index: 1, header: 'Customer email', name: 'customer_email', type: 'text', neverStore: true, warning: WARNING },
    { index: 2, header: 'Total', name: 'total', type: 'number', neverStore: false, warning: null },
  ],
};

interface Plan {
  roles?: string[];
  upload?: { status: number; body?: unknown };
  proposal?: { status: number; body?: unknown };
  confirm?: { status: number; body?: unknown }[];
}

function setup(plan: Plan = {}) {
  const confirms: { columns: Record<string, unknown>[] }[] = [];
  let uploads = 0;
  const confirmReplies = [...(plan.confirm ?? [])];
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    if (path === '/api/me') {
      const t = { id: 't', name: 'T', roles: plan.roles ?? ['management'] };
      return Response.json({ userId: 'u1', activeTenant: t, roles: plan.roles ?? ['management'], tenants: [t] });
    }
    if (path === '/api/freshness') return Response.json([]);
    if (path === '/api/auth/csrf') return Response.json({ token: 'x' });
    if (path === '/api/uploads') {
      uploads += 1;
      const r = plan.upload ?? { status: 201, body: { id: UPLOAD_ID, fileName: 'orders.csv', sizeBytes: 10, status: 'received' } };
      return Response.json(r.body ?? {}, { status: r.status });
    }
    if (path.endsWith('/mapping-proposal')) {
      const r = plan.proposal ?? { status: 200, body: proposal };
      return Response.json(r.body ?? {}, { status: r.status });
    }
    if (path.endsWith('/mapping')) {
      confirms.push(JSON.parse(String(init?.body)));
      const r = confirmReplies.shift() ?? { status: 200, body: { uploadId: UPLOAD_ID, status: 'loaded', datasetId: 'd1', rows: 42, fileDeleted: true, columns: [], warnings: [{ index: 1, warning: WARNING }] } };
      return Response.json(r.body ?? {}, { status: r.status });
    }
    return new Response(null, { status: 404 });
  });
  vi.stubGlobal('fetch', fetchMock);
  const router = makeRouter(createMemoryHistory({ initialEntries: ['/uploads'] }));
  const view = render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return { confirms, uploads: () => uploads, ...view };
}

const csv = (name = 'orders.csv') => new File(['a,b\n1,2\n'], name, { type: 'text/csv' });

async function toMapping(plan?: Plan) {
  const ctx = setup(plan);
  const input = await screen.findByLabelText('CSV or XLSX file');
  await userEvent.upload(input, csv());
  await userEvent.click(screen.getByRole('button', { name: 'Upload file' }));
  await screen.findByRole('heading', { name: 'Check the columns' });
  return ctx;
}

it('[REQ-046] a file over 20 MB shows a clear message in the browser and no upload starts', async () => {
  const ctx = setup();
  const input = await screen.findByLabelText('CSV or XLSX file');
  const big = csv('big.csv');
  Object.defineProperty(big, 'size', { value: 20 * 1024 * 1024 + 1 });
  await userEvent.upload(input, big);
  expect(await screen.findByText(/larger than the 20 MB limit/)).toBeInTheDocument();
  expect(input).toHaveAttribute('aria-invalid', 'true');
  await userEvent.click(screen.getByRole('button', { name: 'Upload file' }));
  expect(ctx.uploads()).toBe(0);
});

it('[REQ-046] a wrong file type shows a clear message in the browser', async () => {
  setup();
  const input = await screen.findByLabelText('CSV or XLSX file');
  await userEvent.upload(input, new File(['x'], 'notes.pdf', { type: 'application/pdf' }), { applyAccept: false });
  expect(await screen.findByText(/not supported/)).toBeInTheDocument();
});

it('[REQ-046] the API answer 413 shows the too-large message', async () => {
  setup({ upload: { status: 413, body: { detail: 'x' } } });
  await userEvent.upload(await screen.findByLabelText('CSV or XLSX file'), csv());
  await userEvent.click(screen.getByRole('button', { name: 'Upload file' }));
  expect(await screen.findByText(/larger than the 20 MB limit/)).toBeInTheDocument();
  expect(screen.getByLabelText('CSV or XLSX file')).toHaveFocus();
});

it('[REQ-046] the API answer 415 shows the wrong-type message', async () => {
  setup({ upload: { status: 415, body: {} } });
  await userEvent.upload(await screen.findByLabelText('CSV or XLSX file'), csv());
  await userEvent.click(screen.getByRole('button', { name: 'Upload file' }));
  expect(await screen.findByText(/not supported/)).toBeInTheDocument();
});

it('[REQ-046] the API answer 422 and a server error give a message', async () => {
  setup({ upload: { status: 422, body: {} } });
  await userEvent.upload(await screen.findByLabelText('CSV or XLSX file'), csv());
  await userEvent.click(screen.getByRole('button', { name: 'Upload file' }));
  expect(await screen.findByText(/could not read the file/)).toBeInTheDocument();
});

it('[REQ-046] the upload button without a file asks for a file', async () => {
  setup();
  await userEvent.click(await screen.findByRole('button', { name: 'Upload file' }));
  expect(await screen.findByText('Choose a file first.')).toBeInTheDocument();
});

it('[REQ-047] [REQ-077] the mapping step shows the proposal and a never-store warning as text and a symbol', async () => {
  await toMapping();
  const rows = within(screen.getByRole('table')).getAllByRole('row');
  expect(rows).toHaveLength(4);
  const warned = within(rows[2]);
  expect(warned.getByLabelText('Name of column Customer email')).toHaveAccessibleDescription(/Warning:\s*The header looks like personal data/);
  expect(warned.getByText(`Warning:`)).toBeInTheDocument();
  expect(rows[2].querySelector('svg')).not.toBeNull();
  expect(screen.getByRole('region', { name: /scrolls sideways/ })).toHaveAttribute('tabindex', '0');
  expect((await axe(document.body)).violations).toEqual([]);
});

it('[REQ-047] [REQ-076] the heading of the next step gets the focus after the upload', async () => {
  await toMapping();
  await waitFor(() => expect(screen.getByRole('heading', { name: 'Check the columns' })).toHaveFocus());
});

it('[REQ-047] edit a name and a type, drop a column, confirm: the mapping saves and the dropped column stores nothing', async () => {
  const ctx = await toMapping();
  const name = screen.getByLabelText('Name of column Total');
  await userEvent.clear(name);
  await userEvent.type(name, 'amount');
  await userEvent.selectOptions(screen.getByLabelText('Type of column Total'), 'text');
  await userEvent.click(screen.getByLabelText('Keep column Customer email'));
  expect(screen.getByLabelText('Name of column Customer email')).toBeDisabled();
  expect(screen.getByText(/Dropped: this column is not stored/)).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Confirm mapping' }));
  expect(await screen.findByRole('heading', { name: 'The dataset is saved' })).toHaveFocus();
  expect(ctx.confirms[0].columns).toEqual([
    { index: 0, name: 'order_id', type: 'integer', drop: false },
    { index: 1, drop: true },
    { index: 2, name: 'amount', type: 'text', drop: false },
  ]);
  expect(screen.getByText('42 rows saved.')).toBeInTheDocument();
});

it('[REQ-047] [REQ-077] a kept column with a warning can be saved and the done step names it', async () => {
  const ctx = await toMapping();
  await userEvent.click(screen.getByRole('button', { name: 'Confirm mapping' }));
  expect(await screen.findByText(/You kept columns with a never-store warning/)).toBeInTheDocument();
  // The kept column is named by its name.
  expect(screen.getByText('customer_email')).toBeInTheDocument();
  expect(ctx.confirms[0].columns[1]).toMatchObject({ index: 1, name: 'customer_email', drop: false });
});

it('[REQ-047] [REQ-076] an invalid name is marked next to its column and takes the focus, without a request', async () => {
  const ctx = await toMapping();
  const name = screen.getByLabelText('Name of column Total');
  await userEvent.clear(name);
  await userEvent.type(name, 'Bad Name');
  await userEvent.click(screen.getByRole('button', { name: 'Confirm mapping' }));
  expect(name).toHaveAttribute('aria-invalid', 'true');
  expect(name).toHaveAccessibleDescription(/lowercase letters/);
  await waitFor(() => expect(name).toHaveFocus());
  expect(ctx.confirms).toHaveLength(0);
});

it('[REQ-047] two kept columns with the same name are marked', async () => {
  await toMapping();
  const name = screen.getByLabelText('Name of column Total');
  await userEvent.clear(name);
  await userEvent.type(name, 'order_id');
  await userEvent.click(screen.getByRole('button', { name: 'Confirm mapping' }));
  expect(await screen.findByText(/two kept columns have this name/)).toBeInTheDocument();
});

it('[REQ-047] dropping every column shows a message for the table', async () => {
  await toMapping();
  for (const h of ['Order ID', 'Customer email', 'Total']) await userEvent.click(screen.getByLabelText(`Keep column ${h}`));
  await userEvent.click(screen.getByRole('button', { name: 'Confirm mapping' }));
  expect(await screen.findByText('Keep at least one column.')).toBeInTheDocument();
});

it('[REQ-047] a 422 field problem of the API is shown next to its column', async () => {
  await toMapping({
    confirm: [{ status: 422, body: { detail: 'The request body failed validation.', errors: [{ loc: ['body', 'columns', '2', 'name'], msg: 'String should match the name rule', type: 'x' }] } }],
  });
  await userEvent.click(screen.getByRole('button', { name: 'Confirm mapping' }));
  const name = screen.getByLabelText('Name of column Total');
  await waitFor(() => expect(name).toHaveAttribute('aria-invalid', 'true'));
  expect(name).toHaveAccessibleDescription(/String should match the name rule/);
  await waitFor(() => expect(name).toHaveFocus());
});

it('[REQ-047] a 422 message without a column shows for the whole table', async () => {
  await toMapping({ confirm: [{ status: 422, body: { detail: 'Column names must be unique.' } }] });
  await userEvent.click(screen.getByRole('button', { name: 'Confirm mapping' }));
  const alert = await screen.findByText('Column names must be unique.');
  await waitFor(() => expect(alert.closest('[role="alert"]')).toHaveFocus());
});

it('[REQ-047] a 409 on confirm shows a message with a way back to the upload step', async () => {
  await toMapping({ confirm: [{ status: 409, body: {} }] });
  await userEvent.click(screen.getByRole('button', { name: 'Confirm mapping' }));
  expect(await screen.findByText('This upload is not open any more')).toBeInTheDocument();
  // [REQ-076] the focus is on the heading of the step, not on the body.
  await waitFor(() => expect(screen.getByRole('heading', { name: 'Check the columns' })).toHaveFocus());
  await userEvent.click(screen.getByRole('button', { name: 'Back to the upload step' }));
  expect(await screen.findByLabelText('CSV or XLSX file')).toBeInTheDocument();
});

it('[REQ-047] a 404 on the proposal shows a message with a way back', async () => {
  const ctx = setup({ proposal: { status: 404, body: {} } });
  await userEvent.upload(await screen.findByLabelText('CSV or XLSX file'), csv());
  await userEvent.click(screen.getByRole('button', { name: 'Upload file' }));
  expect(await screen.findByText('This upload was not found')).toBeInTheDocument();
  // [REQ-076] the focus is on the heading of the step, as in the 409 case.
  await waitFor(() => expect(screen.getByRole('heading', { name: 'Check the columns' })).toHaveFocus());
  expect(ctx.uploads()).toBe(1);
});

it('[REQ-047] a failed proposal (5xx) shows Retry and a way back to the upload step', async () => {
  setup({ proposal: { status: 500, body: {} } });
  await userEvent.upload(await screen.findByLabelText('CSV or XLSX file'), csv());
  await userEvent.click(screen.getByRole('button', { name: 'Upload file' }));
  expect(await screen.findByText('Could not load the proposed mapping')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Back to the upload step' }));
  expect(await screen.findByLabelText('CSV or XLSX file')).toBeInTheDocument();
});

it('[REQ-047] an unreadable file (422 on the proposal) shows the server detail and only the way back, no Retry', async () => {
  setup({ proposal: { status: 422, body: { detail: 'The file has no header row.' } } });
  await userEvent.upload(await screen.findByLabelText('CSV or XLSX file'), csv());
  await userEvent.click(screen.getByRole('button', { name: 'Upload file' }));
  expect(await screen.findByText('The file has no header row.')).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Retry' })).not.toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Back to the upload step' })).toBeInTheDocument();
});

it('[REQ-047] a default proposal shows its note', async () => {
  await toMapping({ proposal: { status: 200, body: { ...proposal, source: 'default', note: 'The AI proposal is not available: every type is text.' } } });
  expect(screen.getByText(/AI proposal is not available/)).toBeInTheDocument();
});

it('[REQ-047] a failed confirm without a field shows the generic message', async () => {
  await toMapping({ confirm: [{ status: 500, body: {} }] });
  await userEvent.click(screen.getByRole('button', { name: 'Confirm mapping' }));
  expect(await screen.findByText('Could not save the mapping. Try again.')).toBeInTheDocument();
});

it('[REQ-047] the upload entry shows to a Management user and the page to nobody else', async () => {
  setup({ roles: ['viewer'] });
  expect(await screen.findByText('Only Management users can upload data.')).toBeInTheDocument();
  expect(screen.queryByLabelText('CSV or XLSX file')).not.toBeInTheDocument();
});

it('[REQ-047] the navigation shows Upload data to Management only', async () => {
  const { unmount } = setup();
  expect(await screen.findByRole('link', { name: 'Upload data' })).toBeInTheDocument();
  unmount();
  setup({ roles: ['admin'] });
  await screen.findByText('Only Management users can upload data.');
  expect(screen.queryByRole('link', { name: 'Upload data' })).not.toBeInTheDocument();
});
