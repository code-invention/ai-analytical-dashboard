import { render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, beforeAll, expect, it, vi } from 'vitest';
import { parsePageId } from './api';
import { ExcludedPagesDialog } from './ExcludedPagesDialog';

// jsdom has no showModal and close; the real one moves the focus into the dialog.
beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function showModal() {
    this.setAttribute('open', '');
  };
  HTMLDialogElement.prototype.close = function close() {
    this.removeAttribute('open');
  };
});

afterEach(() => vi.unstubAllGlobals());

const ID = 'a1b2c3d4e5f60718293a4b5c6d7e8f90';
const DASHED = 'a1b2c3d4-e5f6-0718-293a-4b5c6d7e8f90';
const OTHER = '00112233445566778899aabbccddeeff';
const LIST = '/api/admin/teamos/excluded-pages';

function fakeApi(opts: { list?: () => Response | Promise<Response>; post?: () => Response | Promise<Response>; del?: () => Response } = {}) {
  let pages = [{ pageId: OTHER, addedAt: '2026-12-01T09:00:00Z' }];
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    if (path === '/api/auth/csrf') return Response.json({ token: 'x' });
    if (path === LIST && init?.method === 'POST') {
      const res = (await opts.post?.()) ?? Response.json({ pageId: ID }, { status: 201 });
      if (res.status === 201) pages = [...pages, { pageId: ID, addedAt: '2026-12-09T10:00:00Z' }];
      return res;
    }
    if (path === LIST) return opts.list?.() ?? Response.json(pages);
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

function renderDialog() {
  const onClose = vi.fn();
  const view = render(
    <QueryClientProvider client={new QueryClient()}>
      <ExcludedPagesDialog tenantId="t" onClose={onClose} />
    </QueryClientProvider>,
  );
  return { ...view, onClose };
}

const field = () => screen.findByLabelText('Notion page link');
const add = () => userEvent.click(screen.getByRole('button', { name: 'Leave out' }));
// The X button of the dialog header has the same name and comes first.
const footerClose = () => screen.getAllByRole('button', { name: 'Close' })[1];
const rowButton = () => screen.findByRole('button', { name: 'Remove page 1 from the list' });
const confirmRemove = async () => userEvent.click(await screen.findByRole('button', { name: 'Remove from the list' }));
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

it('[REQ-057] [REQ-077] [REQ-076] the list names a page by its number, shows no page ID, links to Notion in a new tab, and has no axe violation', async () => {
  fakeApi();
  const { container } = renderDialog();
  const dialog = await screen.findByRole('dialog', { name: 'Pages to leave out of TeamOS' });
  expect(within(dialog).getByRole('heading', { level: 2 })).toHaveFocus();
  expect(await within(dialog).findByRole('rowheader', { name: 'Page 1' })).toBeInTheDocument();
  expect(within(dialog).getByText('1 Dec 2026')).toBeInTheDocument();
  expect(within(dialog).getByText(/reads every Notion page that you share with the AIAD integration/)).toBeInTheDocument();
  // Names never IDs (Tech Lead 2026-12-15): the ID is in the link target only.
  expect(dialog.textContent).not.toContain(OTHER);
  const link = within(dialog).getByRole('link', { name: 'Open in Notion: page 1 (new tab)' });
  expect(link).toHaveAttribute('href', `https://www.notion.so/${OTHER}`);
  expect(link).toHaveAttribute('target', '_blank');
  expect(link).toHaveAttribute('rel', 'noopener noreferrer');
  const header = within(dialog).getByRole('columnheader', { name: 'Left out since' });
  expect(header).toHaveClass('h-9.5', 'font-mono', 'text-overline', 'uppercase', 'text-text-muted');
  expect((await axe(container)).violations).toEqual([]);
});

it('[REQ-057] a page added by its link is posted as its ID and appears in the list', async () => {
  const fetchMock = fakeApi();
  renderDialog();
  // Pasted, not typed: about 70 single key presses took over the 5 s test limit on a loaded host (AIAD-456).
  await userEvent.click(await field());
  await userEvent.paste(`https://www.notion.so/team/Page-${DASHED}`);
  await add();
  expect(await screen.findByRole('rowheader', { name: 'Page 2' })).toBeInTheDocument();
  expect(posted(fetchMock)).toEqual([{ pageId: ID }]);
  expect(screen.getByRole('status')).toHaveTextContent('Page added. AIAD removes the data that it stored for the page at the next reconciliation.');
  expect(await field()).toHaveValue('');
});

it('[REQ-057] a value that is not a Notion page link shows an error and sends nothing', async () => {
  const fetchMock = fakeApi();
  renderDialog();
  await userEvent.type(await field(), 'not a page');
  await add();
  // The error is an alert of its own, the field names it, and the focus goes to the field (REQ-076).
  const error = screen.getByText(/not a link to a Notion page/);
  expect(error).toHaveAttribute('role', 'alert');
  const input = await field();
  expect(input).toHaveAttribute('aria-invalid', 'true');
  expect(input.getAttribute('aria-describedby')).toContain(error.id);
  expect(input).toHaveFocus();
  expect(posted(fetchMock)).toEqual([]);
});

it('[REQ-057] the error of the field goes away when the Admin edits the value', async () => {
  fakeApi();
  renderDialog();
  const input = await field();
  await userEvent.type(input, 'nope');
  await add();
  expect(input).toHaveAttribute('aria-invalid', 'true');
  await userEvent.type(input, 'x');
  expect(input).not.toHaveAttribute('aria-invalid');
  expect(screen.queryByText(/not a link to a Notion page/)).not.toBeInTheDocument();
  expect(screen.getByText('In Notion, open the page and copy its link. Paste the link here.')).toBeInTheDocument();
});

it('[REQ-057] a page that is already on the list is reported', async () => {
  fakeApi({ post: () => Response.json({ pageId: OTHER }, { status: 200 }) });
  renderDialog();
  await userEvent.click(await field());
  await userEvent.paste(OTHER);
  await add();
  await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('This page is already on the list.'));
});

it('[REQ-057] a failed add shows an alert and keeps the value', async () => {
  fakeApi({ post: () => new Response(null, { status: 500 }) });
  renderDialog();
  await userEvent.click(await field());
  await userEvent.paste(ID);
  await add();
  expect(await screen.findByRole('alert')).toHaveTextContent('AIAD could not add the page. Try again in a moment.');
  expect(await field()).toHaveValue(ID);
});

it('[REQ-057] [REQ-076] Remove asks first; "Keep on the list" sends no request and returns the focus to the row button', async () => {
  const fetchMock = fakeApi();
  renderDialog();
  await userEvent.click(await rowButton());
  expect(screen.getByText('Page 1 comes off the list. AIAD imports the page again, with everything under it, at the next sync.')).toBeInTheDocument();
  const keep = screen.getByRole('button', { name: 'Keep on the list' });
  expect(keep).toHaveFocus();
  // The confirmation links to the page, so the Admin can see which page comes back.
  const link = screen.getByRole('link', { name: 'Open in Notion: page 1 (new tab)' });
  expect(link).toHaveAttribute('href', `https://www.notion.so/${OTHER}`);
  expect(link).toHaveAttribute('target', '_blank');
  expect(link).toHaveAttribute('rel', 'noopener noreferrer');
  // The removal brings the page back into AIAD: the confirm button is the danger button.
  expect(screen.getByRole('button', { name: 'Remove from the list' })).toHaveClass('bg-error');
  // The confirmation shows in place of the list. Only the X button of the dialog is named "Close" then: the footer has none.
  expect(screen.queryByRole('table')).not.toBeInTheDocument();
  expect(screen.getAllByRole('button', { name: 'Close' })).toHaveLength(1);
  await userEvent.click(keep);
  expect(deletes(fetchMock)).toHaveLength(0);
  expect(await rowButton()).toHaveFocus();
});

it('[REQ-057] [REQ-076] a confirmed removal sends the DELETE, shows the empty list and moves the focus to the field', async () => {
  const fetchMock = fakeApi();
  renderDialog();
  await userEvent.click(await rowButton());
  await confirmRemove();
  expect(await screen.findByText('No page is left out.')).toBeInTheDocument();
  expect(deletes(fetchMock).map(([path]) => path)).toEqual([`${LIST}/${OTHER}`]);
  expect(screen.getByRole('status')).toHaveTextContent('Page removed from the list. AIAD imports it again at the next sync.');
  await waitFor(async () => expect(await field()).toHaveFocus());
});

it('[REQ-076] one live region stays mounted through the confirmation and announces each result once', async () => {
  fakeApi();
  renderDialog();
  await rowButton();
  const live = screen.getByRole('status');
  expect(live).toBeEmptyDOMElement();
  await userEvent.click(await rowButton());
  // The same element is there while the confirmation shows in place of the list.
  expect(screen.getByRole('status')).toBe(live);
  await confirmRemove();
  await waitFor(() => expect(live).toHaveTextContent('Page removed from the list. AIAD imports it again at the next sync.'));
  expect(screen.getByRole('status')).toBe(live);
  // The visible copy of the sentence is hidden from the accessibility tree.
  const copies = screen.getAllByText('Page removed from the list. AIAD imports it again at the next sync.');
  expect(copies).toHaveLength(2);
  expect(copies.filter((el) => el.getAttribute('aria-hidden') === 'true')).toHaveLength(1);
  // A failure is an alert, not a text of the status region.
  await userEvent.type(await field(), 'nope');
  await add();
  expect(live).toBeEmptyDOMElement();
});

it('[REQ-057] a failed removal says so in the confirmation and keeps the page', async () => {
  fakeApi({ del: () => new Response(null, { status: 500 }) });
  renderDialog();
  await userEvent.click(await rowButton());
  await confirmRemove();
  const error = await screen.findByText('AIAD could not remove the page. Try again in a moment.');
  expect(error).toHaveAttribute('role', 'alert');
  await userEvent.click(screen.getByRole('button', { name: 'Keep on the list' }));
  expect(await screen.findByRole('rowheader', { name: 'Page 1' })).toBeInTheDocument();
  // The error belongs to the confirmation: it does not stay in the list view.
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

it('[REQ-057] a removal that answers 404 shows no error and loads the list again', async () => {
  const fetchMock = fakeApi({ del: () => new Response(null, { status: 404 }) });
  renderDialog();
  await userEvent.click(await rowButton());
  await confirmRemove();
  await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Page removed from the list. AIAD imports it again at the next sync.'));
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  expect(fetchMock.mock.calls.filter(([path, init]) => path === LIST && init?.method !== 'POST').length).toBe(2);
});

it('[REQ-057] a failed load shows an alert, and "Try again" loads the list', async () => {
  let fail = true;
  fakeApi({ list: () => (fail ? new Response(null, { status: 500 }) : Response.json([])) });
  renderDialog();
  expect(await screen.findByRole('alert')).toHaveTextContent('AIAD could not load the list. Try again in a moment.');
  fail = false;
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
  expect(await screen.findByText('No page is left out.')).toBeInTheDocument();
});

it('[REQ-076] the confirmation works by keyboard: Enter opens it, Escape goes back to the list, a second Escape closes the dialog', async () => {
  const fetchMock = fakeApi();
  const { onClose } = renderDialog();
  (await rowButton()).focus();
  await userEvent.keyboard('{Enter}');
  expect(await screen.findByRole('button', { name: 'Keep on the list' })).toHaveFocus();
  await userEvent.keyboard('{Escape}');
  expect(await rowButton()).toHaveFocus();
  expect(onClose).not.toHaveBeenCalled();
  await userEvent.keyboard('{Escape}');
  expect(onClose).toHaveBeenCalledTimes(1);
  expect(deletes(fetchMock)).toHaveLength(0);
});

it('[REQ-076] the list announces the loading text once, and Close closes the dialog', async () => {
  fakeApi({ list: () => new Promise<Response>(() => {}) });
  const { onClose } = renderDialog();
  expect(await screen.findByText('Loading the list…')).toHaveAttribute('role', 'status');
  expect(screen.getAllByText('Loading the list…')).toHaveLength(1);
  await userEvent.click(footerClose());
  expect(onClose).toHaveBeenCalledTimes(1);
});

it('[REQ-076] Escape and Close do nothing while a page is added', async () => {
  fakeApi({ post: () => new Promise<Response>(() => {}) });
  const { onClose } = renderDialog();
  await userEvent.click(await field());
  await userEvent.paste(ID);
  await add();
  await waitFor(() => expect(footerClose()).toBeDisabled());
  await userEvent.keyboard('{Escape}');
  // The X button of the dialog header.
  await userEvent.click(screen.getAllByRole('button', { name: 'Close' })[0]);
  expect(onClose).not.toHaveBeenCalled();
});
