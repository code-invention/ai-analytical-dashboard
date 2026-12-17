import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, beforeAll, expect, it, vi } from 'vitest';
import { makeRouter } from '@/router';
import type { Connector } from './api';
import { warmUpApp } from '@/test-warmup';

warmUpApp('/admin/data-sources');

// jsdom has no showModal and close.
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

const idle = { state: 'none', runAfter: null };
const card = (source: string, status: string) =>
  ({
    source,
    status,
    paused: false,
    lastSuccessAt: null,
    lastRun: null,
    counts: {},
    firstImport: idle,
  }) as Connector;

type Reply = { status: number; body: unknown };
const pass: Reply = {
  status: 200,
  body: {
    ok: true,
    failureClass: null,
    entity: null,
    message: 'ok',
    readable: ['people', 'absences'],
  },
};
const permission: Reply = {
  status: 200,
  body: {
    ok: false,
    failureClass: 'permission_missing',
    entity: 'absences',
    message: 'The key cannot read absences. Use a key with read access to absences.',
    readable: [],
  },
};

function setup(replies: Reply[]) {
  let connected = false;
  const posts: { path: string; body: Record<string, string> }[] = [];
  const fetchMock = vi.fn(async (path: string, init?: RequestInit) => {
    if (path === '/api/me') {
      const t = { id: 't', name: 'T', roles: ['admin'] };
      return Response.json({
        userId: 'u1',
        activeTenant: t,
        roles: ['admin'],
        tenants: [t],
      });
    }
    if (path === '/api/freshness') return Response.json([]);
    if (path === '/api/auth/csrf') return Response.json({ token: 'x' });
    if (path === '/api/admin/connectors')
      return Response.json([
        card('moco', 'not_connected'),
        card('teamos', 'not_connected'),
        card('jira', 'not_connected'),
        card('hubspot', connected ? 'connected' : 'not_connected'),
      ]);
    if (path.endsWith('/connect')) {
      posts.push({ path, body: JSON.parse(String(init?.body)) });
      const reply = replies.shift() ?? pass;
      if (reply === pass) connected = true;
      return Response.json(reply.body, { status: reply.status });
    }
    return new Response(null, { status: 404 });
  });
  vi.stubGlobal('fetch', fetchMock);
  const router = makeRouter(createMemoryHistory({ initialEntries: ['/admin/data-sources'] }));
  const view = render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return { posts, fetchMock, ...view };
}

const open = async (name: string) => {
  const button = await screen.findByRole('button', { name: `Connect ${name}` });
  await userEvent.click(button);
  return { button, dialog: await screen.findByRole('dialog') };
};

// The first test renders the cards, opens the first dialog and runs axe on it. One warm-up pass gives that cost its
// own hook budget, so the tests wait only for their own data.
beforeAll(async () => {
  setup([]);
  await userEvent.click(await screen.findByRole('button', { name: 'Connect MOCO' }, { timeout: 50_000 }));
  await axe(await screen.findByRole('dialog', {}, { timeout: 50_000 }));
  cleanup();
  vi.unstubAllGlobals();
}, 60_000);

it('[REQ-089] step 1 shows only the fields of the source, each with help text and an example', async () => {
  setup([]);
  const expected: Record<string, string[]> = {
    MOCO: ['Account name', 'API key'],
    TeamOS: ['Integration secret'],
    Jira: ['Jira site address', 'Service user email', 'API token'],
    HubSpot: ['Access token'],
  };
  for (const [name, labels] of Object.entries(expected)) {
    const { dialog } = await open(name);
    expect(dialog.querySelectorAll('input')).toHaveLength(labels.length);
    for (const label of labels) {
      const input = within(dialog).getByLabelText(label);
      const secret = input.getAttribute('name') === 'secret';
      expect(input.getAttribute('autocomplete')).toBe(secret ? 'new-password' : 'off');
      if (secret) expect(input).toHaveAttribute('data-1p-ignore');
      expect(input).toHaveAccessibleDescription(/\S/);
    }
    expect(within(dialog).getByText('Step 1 of 4: Access')).toBeInTheDocument();
    await userEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  }
  const { dialog } = await open('MOCO');
  expect(within(dialog).getByLabelText('Account name')).toHaveAccessibleDescription(/Example: example/);
  expect(within(dialog).getByLabelText('API key')).toHaveAccessibleDescription(/read-only access/);
});

it('[REQ-089] [REQ-076] a pasted secret is accepted and masked, and "Show" shows it with aria-pressed', async () => {
  setup([]);
  const { dialog } = await open('HubSpot');
  const field = within(dialog).getByLabelText('Access token');
  expect(field).toHaveAttribute('type', 'password');
  await userEvent.click(field);
  await userEvent.paste('pat-synthetic-123');
  expect(field).toHaveValue('pat-synthetic-123');
  const show = within(dialog).getByRole('button', {
    name: 'Show Access token',
  });
  expect(show).toHaveAttribute('aria-pressed', 'false');
  await userEvent.click(show);
  expect(field).toHaveAttribute('type', 'text');
  expect(show).toHaveAttribute('aria-pressed', 'true');
});

it('[REQ-089] [REQ-100] a MOCO account name of the wrong form shows a message by the field and the dialog stays on step 1', async () => {
  const { posts } = setup([]);
  const { dialog } = await open('MOCO');
  await userEvent.click(within(dialog).getByLabelText('Account name'));
  await userEvent.paste('example.com');
  await userEvent.click(within(dialog).getByLabelText('API key'));
  await userEvent.paste('key');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  const address = within(dialog).getByLabelText('Account name');
  expect(address).toHaveAccessibleDescription(/Enter the account name only\. Use letters, numbers and hyphens\./);
  expect(address).toHaveAttribute('aria-invalid', 'true');
  expect(address).toHaveFocus();
  expect(within(dialog).getByText('Step 1 of 4: Access')).toBeInTheDocument();
  expect(posts).toHaveLength(0);
});

it('[REQ-089] empty fields and a bad email show a message each', async () => {
  const { posts } = setup([]);
  const { dialog } = await open('Jira');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(within(dialog).getByText('Enter the jira site address.')).toBeInTheDocument();
  expect(within(dialog).getByText('Enter the api token.')).toBeInTheDocument();
  await userEvent.click(within(dialog).getByLabelText('Jira site address'));
  await userEvent.paste('example.atlassian.net');
  await userEvent.click(within(dialog).getByLabelText('Service user email'));
  await userEvent.paste('not-an-email');
  await userEvent.click(within(dialog).getByLabelText('API token'));
  await userEvent.paste('tok');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(within(dialog).getByText('Enter a valid email address.')).toBeInTheDocument();
  expect(posts).toHaveLength(0);
});

it('[REQ-089] a server 422 shows its message by the field and the dialog stays on step 1', async () => {
  setup([
    {
      status: 422,
      body: {
        errors: [{ field: 'baseUrl', message: 'This address is not allowed.' }],
      },
    },
  ]);
  const { dialog } = await open('MOCO');
  await userEvent.click(within(dialog).getByLabelText('Account name'));
  await userEvent.paste('example');
  await userEvent.click(within(dialog).getByLabelText('API key'));
  await userEvent.paste('key');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText('This address is not allowed.')).toBeInTheDocument();
  expect(within(dialog).getByText('Step 1 of 4: Access')).toBeInTheDocument();
  expect(within(dialog).getByLabelText('API key')).toHaveValue('key');
  await waitFor(() => expect(within(dialog).getByLabelText('Account name')).toHaveFocus());
});

it('[REQ-090] a failed test shows the message, "Back" keeps the values and "Test again" retries', async () => {
  const { posts } = setup([permission, permission, pass]);
  const { dialog } = await open('MOCO');
  await userEvent.click(within(dialog).getByLabelText('Account name'));
  await userEvent.paste('example');
  await userEvent.click(within(dialog).getByLabelText('API key'));
  await userEvent.paste('key');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText(/cannot read absences/)).toBeInTheDocument();
  expect(within(dialog).getByText('Step 2 of 4: Test')).toBeInTheDocument();
  expect(screen.getByRole('heading', { level: 2, name: 'Connect MOCO: Test' })).toHaveFocus();

  await userEvent.click(within(dialog).getByRole('button', { name: 'Back' }));
  expect(screen.getByRole('heading', { level: 2, name: 'Connect MOCO: Access' })).toHaveFocus();
  expect(within(dialog).getByLabelText('Account name')).toHaveValue('example');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByRole('button', { name: 'Test again' })).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Test again' }));
  expect(await within(dialog).findByText(/AIAD can read: people, absences/)).toBeInTheDocument();
  expect(posts).toHaveLength(3);
});

it('[REQ-090] a network failure shows a plain message with "Back" and "Test again"', async () => {
  setup([{ status: 503, body: {} }]);
  const { dialog } = await open('TeamOS');
  await userEvent.click(within(dialog).getByLabelText('Integration secret'));
  await userEvent.paste('secret');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText('AIAD could not run the test. Try again in a moment.')).toBeInTheDocument();
  expect(within(dialog).getByRole('button', { name: 'Back' })).toBeInTheDocument();
});

it('[REQ-002] [REQ-089] a pass sends the secret once in the body, then the card shows "Connected" after the dialog closes', async () => {
  const { posts, fetchMock } = setup([pass]);
  const { dialog } = await open('HubSpot');
  const typed = 'pat-synthetic-123';
  await userEvent.click(within(dialog).getByLabelText('Access token'));
  await userEvent.paste(typed);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText('The access works. AIAD stored it.')).toBeInTheDocument();
  expect(posts).toEqual([
    {
      path: '/api/admin/connectors/hubspot/connect',
      body: { secret: typed },
    },
  ]);
  expect(fetchMock.mock.calls.some(([p]) => String(p).includes('pat-synthetic'))).toBe(false);
  await userEvent.click(within(dialog).getAllByRole('button', { name: 'Close' }).at(-1)!);
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  const hubspot = (await screen.findByRole('heading', { name: 'HubSpot' })).closest('div.rounded-lg') as HTMLElement;
  await waitFor(() => expect(within(hubspot).getByText('Connected')).toBeInTheDocument());
  // The card turned "Connected" and lost its button: the focus is on the card heading, not on the page body.
  await waitFor(() => expect(screen.getByRole('heading', { name: 'HubSpot' })).toHaveFocus());
});

it('[REQ-076] Escape with unsaved values asks for a confirmation, and the focus returns to the card button', async () => {
  const { posts } = setup([]);
  const { button, dialog } = await open('HubSpot');
  await userEvent.click(within(dialog).getByLabelText('Access token'));
  await userEvent.paste('abc');
  await userEvent.keyboard('{Escape}');
  expect(within(dialog).getByText('Close without saving?')).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Keep editing' }));
  expect(within(dialog).getByLabelText('Access token')).toHaveValue('abc');
  expect(posts).toHaveLength(0);
  await userEvent.keyboard('{Escape}');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Close and discard' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(button).toHaveFocus();
});

it('[REQ-076] Escape on an untouched step 1 closes without a question', async () => {
  setup([]);
  await open('TeamOS');
  await userEvent.keyboard('{Escape}');
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
});

it('[REQ-076] the dialog has no axe violation on step 1, with an error, and on step 2', async () => {
  setup([permission]);
  const { dialog } = await open('MOCO');
  expect((await axe(dialog)).violations).toEqual([]);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect((await axe(dialog)).violations).toEqual([]);
  await userEvent.click(within(dialog).getByLabelText('Account name'));
  await userEvent.paste('example');
  await userEvent.click(within(dialog).getByLabelText('API key'));
  await userEvent.paste('key');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  await within(dialog).findByText(/cannot read absences/);
  expect((await axe(dialog)).violations).toEqual([]);
});

it('[REQ-089] a 422 with no error for a field shows the plain failure message', async () => {
  setup([
    {
      status: 422,
      body: {
        errors: [{ loc: ['body', 'secret'], msg: 'too long', type: 'string_too_long' }],
      },
    },
  ]);
  const { dialog } = await open('TeamOS');
  await userEvent.click(within(dialog).getByLabelText('Integration secret'));
  await userEvent.paste('abc');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText('AIAD could not run the test. Try again in a moment.')).toBeInTheDocument();
});

it('[REQ-089] the inputs stop at the length the server takes', async () => {
  setup([]);
  const { dialog } = await open('Jira');
  expect(within(dialog).getByLabelText('Jira site address')).toHaveAttribute('maxlength', '2048');
  expect(within(dialog).getByLabelText('Service user email')).toHaveAttribute('maxlength', '256');
  expect(within(dialog).getByLabelText('API token')).toHaveAttribute('maxlength', '4096');
});

it('[REQ-100] a pasted full address becomes the account name when the Admin leaves the field, and the request does not change', async () => {
  const { posts } = setup([pass]);
  const { dialog } = await open('MOCO');
  const account = within(dialog).getByLabelText('Account name');
  for (const pasted of ['example.mocoapp.com', 'https://example.mocoapp.com/', ' HTTPS://example.mocoapp.com/activities ']) {
    await userEvent.clear(account);
    await userEvent.paste(pasted);
    await userEvent.click(within(dialog).getByLabelText('API key'));
    expect(account).toHaveValue('example');
  }
  await userEvent.paste('key');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText('The access works. AIAD stored it.')).toBeInTheDocument();
  expect(posts).toEqual([{ path: '/api/admin/connectors/moco/connect', body: { baseUrl: 'example.mocoapp.com', secret: 'key' } }]);
});

it('[REQ-100] Enter in the account field sends the address also when the field still holds a pasted full address', async () => {
  const { posts } = setup([pass]);
  const { dialog } = await open('MOCO');
  await userEvent.click(within(dialog).getByLabelText('API key'));
  await userEvent.paste('key');
  await userEvent.click(within(dialog).getByLabelText('Account name'));
  await userEvent.paste('https://example.mocoapp.com/');
  // Enter submits the form with no blur before it. The "Next" button is outside the form element (form attribute),
  // and user-event does not submit through it, so the test sends the submit event of the Enter key.
  fireEvent.submit(dialog.querySelector('form')!);
  expect(await within(dialog).findByText('The access works. AIAD stored it.')).toBeInTheDocument();
  expect(posts[0].body).toEqual({ baseUrl: 'example.mocoapp.com', secret: 'key' });
});

it.each(['https://example.mocoapp.com:443/users?tab=1#top', 'example.mocoapp.com?tab=1', 'example.mocoapp.com#top', 'EXAMPLE.mocoapp.com:443'])(
  '[REQ-100] a pasted address with a port, a query or a fragment (%s) becomes the account name',
  async (pasted) => {
    const { posts } = setup([pass]);
    const { dialog } = await open('MOCO');
    await userEvent.click(within(dialog).getByLabelText('API key'));
    await userEvent.paste('key');
    await userEvent.click(within(dialog).getByLabelText('Account name'));
    await userEvent.paste(pasted);
    fireEvent.submit(dialog.querySelector('form')!);
    expect(await within(dialog).findByText('The access works. AIAD stored it.')).toBeInTheDocument();
    expect(posts[0].body.baseUrl.toLowerCase()).toBe('example.mocoapp.com');
  },
);

it.each(['example-', `${'a'.repeat(64)}`])('[REQ-100] [REQ-089] an account name that is not a DNS label (%s) shows the form message and sends nothing', async (name) => {
  const { posts } = setup([pass]);
  const { dialog } = await open('MOCO');
  await userEvent.click(within(dialog).getByLabelText('API key'));
  await userEvent.paste('key');
  await userEvent.click(within(dialog).getByLabelText('Account name'));
  await userEvent.paste(name);
  fireEvent.submit(dialog.querySelector('form')!);
  expect(within(dialog).getByLabelText('Account name')).toHaveAttribute('aria-invalid', 'true');
  expect(posts).toHaveLength(0);
});

it('[REQ-095] [REQ-076] a pass with a warning of the server shows the warning under the result', async () => {
  const warning = 'AIAD saved the new access, but Notion did not confirm the end of the old one. Remove the old AIAD connection in Notion under Settings, then Connections.';
  setup([{ ...pass, body: { ...(pass.body as object), warning } }]);
  const { dialog } = await open('TeamOS');
  await userEvent.click(within(dialog).getByLabelText('Integration secret'));
  await userEvent.paste('key');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText('The access works. AIAD stored it.')).toBeInTheDocument();
  const alert = within(dialog).getByText('The old connection can still be active.').closest('[role="alert"]') as HTMLElement;
  expect(within(alert).getByText(warning)).toBeInTheDocument();
  expect((await axe(dialog)).violations).toEqual([]);
});

it('[REQ-100] [REQ-076] step 1 for MOCO shows the suffix after the account name, three numbered steps and no address field', async () => {
  setup([]);
  const { dialog } = await open('MOCO');
  const account = within(dialog).getByLabelText('Account name');
  const suffix = within(dialog).getByText('.mocoapp.com');
  // The suffix is a part of the description of the field: a screen reader says it with the field.
  expect(account.getAttribute('aria-describedby')?.split(' ')).toContain(suffix.id);
  expect(account).toHaveAccessibleDescription(/^\.mocoapp\.com /);
  const steps = within(dialog).getByRole('list', { name: 'How to get the API key' });
  expect(steps.tagName).toBe('OL');
  expect(within(steps).getAllByRole('listitem').map((item) => item.textContent)).toEqual([
    'Open "Settings > Extensions > API & Webhooks" in MOCO.',
    'Create an account API key with read-only access.',
    'Paste the key in the field below.',
  ]);
  expect(within(dialog).queryByLabelText(/address/i)).not.toBeInTheDocument();
  // The steps are for MOCO only.
  await userEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  const jira = (await open('Jira')).dialog;
  expect(within(jira).queryByRole('list', { name: 'How to get the API key' })).not.toBeInTheDocument();
  expect(within(jira).queryByText('.mocoapp.com')).not.toBeInTheDocument();
});

it('[REQ-100] [REQ-076] "Open MOCO" is not available without a valid account name, and opens the account in a new tab with one', async () => {
  setup([]);
  const { dialog } = await open('MOCO');
  const off = within(dialog).getByRole('button', { name: 'Open MOCO' });
  expect(off).toBeDisabled();
  expect(off).toHaveAccessibleDescription('Enter the account name first.');
  // A disabled submit button stops Enter in a field: this button is not a submit button.
  expect(off).toHaveAttribute('type', 'button');
  const account = within(dialog).getByLabelText('Account name');
  await userEvent.click(account);
  await userEvent.paste('example.com');
  expect(within(dialog).getByRole('button', { name: 'Open MOCO' })).toBeDisabled();
  expect(within(dialog).queryByRole('link')).not.toBeInTheDocument();
  await userEvent.clear(account);
  await userEvent.paste('example');
  const link = within(dialog).getByRole('link', { name: 'Open MOCO (new tab)' });
  expect(link).toHaveAttribute('href', 'https://example.mocoapp.com');
  expect(link).toHaveAttribute('target', '_blank');
  expect(link).toHaveAttribute('rel', 'noopener noreferrer');
  expect(within(dialog).getByText('MOCO opens in a new tab.')).toBeInTheDocument();
  expect(within(dialog).queryByRole('button', { name: 'Open MOCO' })).not.toBeInTheDocument();
  expect((await axe(dialog)).violations).toEqual([]);
});

it('[REQ-076] Escape and Close do nothing while the test runs, and a pass after that still updates the card', async () => {
  const { fetchMock } = setup([]);
  const original = fetchMock.getMockImplementation()!;
  let release: () => void = () => {};
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  fetchMock.mockImplementation(async (path: string, init?: RequestInit) => {
    if (path.endsWith('/connect')) await gate;
    return original(path, init);
  });
  const { dialog } = await open('HubSpot');
  await userEvent.click(within(dialog).getByLabelText('Access token'));
  await userEvent.paste('abc');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText('Testing the access…')).toBeInTheDocument();
  await userEvent.keyboard('{Escape}');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Close' }));
  expect(within(dialog).queryByText('Close without saving?')).not.toBeInTheDocument();
  expect(screen.getByRole('dialog')).toBeInTheDocument();
  release();
  expect(await within(dialog).findByText('The access works. AIAD stored it.')).toBeInTheDocument();
  await userEvent.click(within(dialog).getAllByRole('button', { name: 'Close' }).at(-1)!);
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  const hubspot = screen.getByRole('heading', { name: 'HubSpot' }).closest('div.rounded-lg') as HTMLElement;
  await waitFor(() => expect(within(hubspot).getByText('Connected')).toBeInTheDocument());
});

it('[REQ-089] a 422 that names a field the form does not show gives the plain failure message', async () => {
  setup([{ status: 422, body: { errors: [{ field: 'account', message: 'Not allowed.' }] } }]);
  const { dialog } = await open('MOCO');
  await userEvent.click(within(dialog).getByLabelText('Account name'));
  await userEvent.paste('example');
  await userEvent.click(within(dialog).getByLabelText('API key'));
  await userEvent.paste('abc');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  expect(await within(dialog).findByText('AIAD could not run the test. Try again in a moment.')).toBeInTheDocument();
});

it('[REQ-076] "Keep editing" on the failed step puts the focus on the step heading', async () => {
  setup([permission]);
  const { dialog } = await open('MOCO');
  await userEvent.click(within(dialog).getByLabelText('Account name'));
  await userEvent.paste('example');
  await userEvent.click(within(dialog).getByLabelText('API key'));
  await userEvent.paste('key');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Next' }));
  await within(dialog).findByText(/cannot read absences/);
  await userEvent.keyboard('{Escape}');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Keep editing' }));
  expect(screen.getByRole('heading', { level: 2, name: 'Connect MOCO: Test' })).toHaveFocus();
});
