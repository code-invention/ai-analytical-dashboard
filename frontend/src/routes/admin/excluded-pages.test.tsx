import { configure, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, beforeAll, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';
import { parsePageId } from '@/features/excluded-pages/api';
import { BUSY_HOST_WAIT_MS, warmUpApp } from '@/test-warmup';

configure({ asyncUtilTimeout: BUSY_HOST_WAIT_MS });
warmUpApp('/admin/excluded-pages');

// jsdom has no showModal and close; the real one moves the focus into the dialog.
beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function showModal() {
    this.setAttribute('open', '');
    this.querySelector<HTMLElement>('input, button')?.focus();
  };
  HTMLDialogElement.prototype.close = function close() {
    this.removeAttribute('open');
  };
});

afterEach(() => vi.unstubAllGlobals());

const ID = 'a1b2c3d4e5f60718293a4b5c6d7e8f90';
const DASHED = 'a1b2c3d4-e5f6-0718-293a-4b5c6d7e8f90';
const OTHER = '00112233445566778899aabbccddeeff';

function fakeApi(opts: { roles?: string[]; list?: () => Response | Promise<Response>; post?: () => Response; del?: () => Response } = {}) {
  let pages = [{ pageId: OTHER, addedAt: '2026-12-01T09:00:00Z' }];
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    const roles = opts.roles ?? ['admin'];
    if (path === '/api/me')
      return Response.json({ userId: 'u1', activeTenant: { id: 't', name: 'T' }, roles, tenants: [{ id: 't', name: 'T', roles }] });
    if (path === '/api/freshness') return Response.json([]);
    if (path === '/api/auth/csrf') return Response.json({ token: 'x' });
    if (path === '/api/admin/teamos/excluded-pages' && init?.method === 'GET') return opts.list?.() ?? Response.json(pages);
    if (path === '/api/admin/teamos/excluded-pages' && init?.method === 'POST') {
      const res = opts.post?.() ?? Response.json({ pageId: ID }, { status: 201 });
      if (res.ok) pages = [...pages, { pageId: ID, addedAt: '2026-12-09T10:00:00Z' }];
      return res;
    }
    if (init?.method === 'DELETE') {
      const res = opts.del?.() ?? new Response(null, { status: 204 });
      if (res.ok) pages = [];
      return res;
    }
    return new Response(null, { status: 404 });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function renderPage() {
  const router = makeRouter(createMemoryHistory({ initialEntries: ['/admin/excluded-pages'] }));
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

const rowButton = () => screen.findByRole('button', { name: `Remove page ${OTHER} from the list` });
const confirmRemove = async () =>
  userEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Remove' }));
const deletes = (fetchMock: ReturnType<typeof fakeApi>) => fetchMock.mock.calls.filter(([, init]) => init?.method === 'DELETE');

const posted = (fetchMock: ReturnType<typeof fakeApi>) =>
  fetchMock.mock.calls.filter(([, init]) => init?.method === 'POST').map(([, init]) => JSON.parse(String(init?.body)));

it('[REQ-057] parsePageId reads a URL, a dashed ID and a plain ID, and refuses anything else', () => {
  expect(parsePageId(ID)).toBe(ID);
  expect(parsePageId(` ${DASHED.toUpperCase()} `)).toBe(ID);
  expect(parsePageId(`https://www.notion.so/demo-workspace/Handbook-Page-${ID}?v=1#top`)).toBe(ID);
  expect(parsePageId('https://www.notion.so/demo-workspace/Handbook')).toBeNull();
  expect(parsePageId('')).toBeNull();
});

it('[REQ-057] a peek URL gives the page in p, not the database in the path', () => {
  const base = `https://www.notion.so/demo-workspace/${OTHER}?v=${OTHER}`;
  expect(parsePageId(`${base}&p=${ID}&pm=s`)).toBe(ID);
  expect(parsePageId(`${base}&p=${DASHED}&pm=s`)).toBe(ID);
  expect(parsePageId(`${base}&p=not-an-id&pm=s`)).toBeNull();
  expect(parsePageId(`${base}&p=&pm=s`)).toBeNull();
});

it('[REQ-057] an ID with 33 hex characters is refused, not cut to its last 32', () => {
  expect(parsePageId(`0${ID}`)).toBeNull();
  expect(parsePageId(`https://www.notion.so/demo-workspace/Handbook-0${ID}`)).toBeNull();
});

it('[REQ-057] the list shows the page, the count and the reconciliation note, and has no axe violation', async () => {
  fakeApi();
  const { container } = renderPage();
  expect(await screen.findByRole('heading', { level: 1, name: 'Excluded pages' })).toBeInTheDocument();
  expect(await screen.findByText(OTHER)).toBeInTheDocument();
  expect(screen.getByText('1 page excluded from TeamOS')).toBeInTheDocument();
  expect(screen.getByText('Existing data goes at the next reconciliation.')).toBeInTheDocument();
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-057] a page added by URL is posted as its ID and appears in the list', async () => {
  const fetchMock = fakeApi();
  renderPage();
  await userEvent.click(await screen.findByLabelText('Page URL or ID'));
  await userEvent.paste(`https://www.notion.so/team/Page-${DASHED}`);
  await userEvent.click(screen.getByRole('button', { name: 'Exclude page' }));
  expect(await screen.findByText(ID)).toBeInTheDocument();
  expect(posted(fetchMock)).toEqual([{ pageId: ID }]);
  expect(screen.getByText('Page excluded. Its data goes at the next reconciliation.')).toBeInTheDocument();
  expect(screen.getByLabelText('Page URL or ID')).toHaveValue('');
});

it('[REQ-057] a value without a page ID shows an error and sends nothing', async () => {
  const fetchMock = fakeApi();
  renderPage();
  await userEvent.click(await screen.findByLabelText('Page URL or ID'));
  await userEvent.paste('not a page');
  await userEvent.click(screen.getByRole('button', { name: 'Exclude page' }));
  expect(screen.getByText(/not a Notion page URL or ID/)).toBeInTheDocument();
  expect(screen.getByLabelText('Page URL or ID')).toHaveAttribute('aria-invalid', 'true');
  expect(posted(fetchMock)).toEqual([]);
});

it('[REQ-057] a page that is already listed is reported', async () => {
  fakeApi({ post: () => Response.json({ pageId: OTHER }, { status: 200 }) });
  renderPage();
  await userEvent.click(await screen.findByLabelText('Page URL or ID'));
  await userEvent.paste(OTHER);
  await userEvent.click(screen.getByRole('button', { name: 'Exclude page' }));
  expect(await screen.findByText('This page is already on the list.')).toBeInTheDocument();
});

it('[REQ-057] a failed add shows an error message', async () => {
  fakeApi({ post: () => new Response(null, { status: 500 }) });
  renderPage();
  await userEvent.click(await screen.findByLabelText('Page URL or ID'));
  await userEvent.paste(ID);
  await userEvent.click(screen.getByRole('button', { name: 'Exclude page' }));
  expect(await screen.findByText('Could not exclude the page. Try again.')).toBeInTheDocument();
});

it('[REQ-057] removing a page deletes it and shows the empty state', async () => {
  const fetchMock = fakeApi();
  renderPage();
  await userEvent.click(await rowButton());
  await confirmRemove();
  expect(await screen.findByText('No pages are excluded')).toBeInTheDocument();
  expect(fetchMock.mock.calls.some(([p, i]) => p === `/api/admin/teamos/excluded-pages/${OTHER}` && i?.method === 'DELETE')).toBe(true);
});

it('[REQ-057] a failed remove keeps the page and shows an error', async () => {
  fakeApi({ del: () => new Response(null, { status: 500 }) });
  renderPage();
  await userEvent.click(await rowButton());
  await confirmRemove();
  expect(await screen.findByText('Could not remove the page. Try again.')).toBeInTheDocument();
  expect(screen.getByText(OTHER)).toBeInTheDocument();
});

it('[REQ-057] a failed load shows an error with Try again', async () => {
  let fail = true;
  fakeApi({ list: () => (fail ? new Response(null, { status: 500 }) : Response.json([])) });
  renderPage();
  expect(await screen.findByText('Could not load the excluded pages.')).toBeInTheDocument();
  fail = false;
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
  await waitFor(() => expect(screen.getByText('No pages are excluded')).toBeInTheDocument());
});

it('[REQ-057] a non-Admin sees the Admin-only page and no request goes to the list', async () => {
  const fetchMock = fakeApi({ roles: ['management'] });
  renderPage();
  expect(await screen.findByText('Only Admins can open this page.')).toBeInTheDocument();
  expect(fetchMock.mock.calls.some(([p]) => p === '/api/admin/teamos/excluded-pages')).toBe(false);
});

it('[REQ-057] a remove that answers 404 shows no error and refreshes the list', async () => {
  const fetchMock = fakeApi({ del: () => new Response(null, { status: 404 }) });
  renderPage();
  await userEvent.click(await rowButton());
  await confirmRemove();
  expect(await screen.findByText('Page removed from the list. TeamOS imports it again at the next sync.')).toBeInTheDocument();
  expect(screen.queryByText('Could not remove the page. Try again.')).not.toBeInTheDocument();
  await waitFor(() =>
    expect(fetchMock.mock.calls.filter(([p, i]) => p === '/api/admin/teamos/excluded-pages' && i?.method === 'GET').length).toBe(2),
  );
});

it('[REQ-057] the invalid-input hint goes away when the Admin edits the value', async () => {
  fakeApi();
  renderPage();
  const field = await screen.findByLabelText('Page URL or ID');
  await userEvent.click(field);
  await userEvent.paste('nope');
  await userEvent.click(screen.getByRole('button', { name: 'Exclude page' }));
  expect(field).toHaveAttribute('aria-invalid', 'true');
  await userEvent.click(field);
  await userEvent.paste('x');
  expect(field).toHaveAttribute('aria-invalid', 'false');
  expect(screen.queryByText(/not a Notion page URL or ID/)).not.toBeInTheDocument();
});

it('[REQ-057] Remove asks first, and Cancel sends no request and returns the focus to the row button', async () => {
  const fetchMock = fakeApi();
  renderPage();
  const button = await rowButton();
  await userEvent.click(button);
  const dialog = await screen.findByRole('dialog');
  expect(within(dialog).getByRole('heading', { level: 2 })).toHaveFocus();
  expect(within(dialog).getByText(`Page ${OTHER} comes off the list. AIAD imports the page again, with everything under it, at the next sync.`)).toBeInTheDocument();
  expect(deletes(fetchMock)).toHaveLength(0);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(deletes(fetchMock)).toHaveLength(0);
  expect(button).toHaveFocus();
});

it('[REQ-057] Confirm sends the DELETE and moves the focus to the field', async () => {
  const fetchMock = fakeApi();
  renderPage();
  await userEvent.click(await rowButton());
  await confirmRemove();
  await waitFor(() => expect(deletes(fetchMock)).toHaveLength(1));
  expect(deletes(fetchMock)[0][0]).toBe(`/api/admin/teamos/excluded-pages/${OTHER}`);
  await waitFor(() => expect(screen.getByLabelText('Page URL or ID')).toHaveFocus());
});

it('[REQ-057] the confirmation works by keyboard: Enter opens it, Escape cancels it', async () => {
  const fetchMock = fakeApi();
  renderPage();
  const button = await rowButton();
  button.focus();
  await userEvent.keyboard('{Enter}');
  expect(await screen.findByRole('dialog')).toBeInTheDocument();
  await userEvent.keyboard('{Escape}');
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(deletes(fetchMock)).toHaveLength(0);
  expect(button).toHaveFocus();
});

it('[REQ-076] the loading region announces the loading text once', async () => {
  fakeApi({ list: () => new Promise<Response>(() => {}) });
  renderPage();
  const busy = await waitFor(() => {
    const el = document.querySelector('[role="status"] [aria-busy="true"]');
    expect(el).not.toBeNull();
    return el as HTMLElement;
  });
  const region = busy.closest('[role="status"]') as HTMLElement;
  expect(region.textContent?.match(/Loading/g)).toHaveLength(1);
});

it('[REQ-076] the table header, the text cells and the action cell follow the Artifact table', async () => {
  fakeApi();
  renderPage();
  const cell = (await screen.findByText(OTHER)).closest('td');
  expect(cell).toHaveClass('py-3');
  // The small button keeps the row at 44 px: the action cell stays py-2.
  expect((await rowButton()).closest('td')).toHaveClass('py-2');
  const header = screen.getByRole('columnheader', { name: 'Page ID' });
  expect(header).toHaveClass('h-9.5', 'font-mono', 'text-overline', 'uppercase', 'text-text-muted');
});
