import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import userEvent from '@testing-library/user-event';
import { RouterProvider, createMemoryHistory } from '@tanstack/react-router';
import { axe } from 'jest-axe';
import { makeRouter } from '@/router';

// jsdom has no showModal and close.
beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function showModal() {
    this.setAttribute('open', '');
  };
  HTMLDialogElement.prototype.close = function close() {
    this.removeAttribute('open');
  };
});
afterEach(() => vi.unstubAllGlobals());

const dashboards = [
  { id: 'ov', title: 'Management Overview', kind: 'shared', editable: false, prebuilt: true },
  { id: 'd1', title: 'Team Hours', kind: 'own', editable: true, prebuilt: false },
  { id: 'as', title: 'Asana', kind: 'shared', editable: false, prebuilt: true },
];
const clients = [
  { id: 'c1', name: 'Fabrikam Demo GmbH' },
  { id: 'c2', name: 'Contoso Example Ltd' },
];

async function renderApp(roles = ['management']) {
  const me = {
    userId: 'u1',
    name: 'Ada Example',
    activeTenant: { id: 't1', name: 'Tenant One' },
    roles,
    tenants: [{ id: 't1', name: 'Tenant One', roles }],
  };
  const bodies: Record<string, unknown> = { '/api/me': me, '/api/dashboards': dashboards, '/api/clients': clients };
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string) => ({
      ok: path in bodies,
      status: path in bodies ? 200 : 404,
      json: async () => bodies[path] ?? {},
    })),
  );
  const router = makeRouter(createMemoryHistory({ initialEntries: ['/metrics'] }));
  render(
    <QueryClientProvider client={new QueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  await screen.findByRole('button', { name: /^Search/ });
  return router;
}

const openPalette = async () => {
  await userEvent.click(screen.getByRole('button', { name: /^Search/ }));
  return screen.findByRole('dialog', { name: 'Search and jump to' });
};
const activeOption = (input: HTMLElement) => document.getElementById(input.getAttribute('aria-activedescendant') ?? '');

describe('search palette of the top bar', () => {
  it('[REQ-083] lists pages, dashboards and clients, and opens the typed match with Enter', async () => {
    const router = await renderApp();
    const dialog = await openPalette();
    const input = within(dialog).getByRole('combobox', { name: 'Search pages, dashboards and clients' });
    expect(input).toHaveFocus();
    const list = within(dialog).getByRole('listbox', { name: 'Results' });
    expect(within(within(list).getByRole('group', { name: 'Pages' })).getByRole('option', { name: 'Metrics' })).toBeInTheDocument();
    // The Management Overview is a page, so it does not show a second time as a dashboard.
    // The dashboard of an app has no menu item, so it shows here (REQ-094).
    const boards = await within(list).findByRole('group', { name: 'Dashboards' });
    expect(within(boards).getAllByRole('option').map((o) => o.textContent)).toEqual(['Team Hours', 'Asana']);
    expect(within(within(list).getByRole('group', { name: 'Clients' })).getAllByRole('option')).toHaveLength(2);

    await userEvent.type(input, 'fabri');
    expect(within(dialog).getAllByRole('option').map((o) => o.textContent)).toEqual(['Fabrikam Demo GmbH']);
    expect(within(dialog).getByRole('status')).toHaveTextContent('1 result');
    expect(activeOption(input)).toHaveTextContent('Fabrikam Demo GmbH');
    await userEvent.keyboard('{Enter}');
    await waitFor(() => expect(router.state.location.pathname).toBe('/clients/c1'));
    expect(screen.queryByRole('dialog', { name: 'Search and jump to' })).not.toBeInTheDocument();
  });

  it('[REQ-076] opens with Ctrl K, moves with the arrow keys, Home and End, and gives the focus back on Escape', async () => {
    await renderApp();
    await userEvent.keyboard('{Control>}k{/Control}');
    const dialog = await screen.findByRole('dialog', { name: 'Search and jump to' });
    const input = within(dialog).getByRole('combobox');
    await within(dialog).findByRole('group', { name: 'Clients' });
    const options = within(dialog).getAllByRole('option');
    expect(activeOption(input)).toBe(options[0]);
    expect(options[0]).toHaveAttribute('aria-selected', 'true');
    await userEvent.keyboard('{ArrowDown}');
    expect(activeOption(input)).toBe(options[1]);
    await userEvent.keyboard('{End}');
    expect(activeOption(input)).toBe(options[options.length - 1]);
    // The list is a loop: down from the last result goes to the first one, up from the first to the last.
    await userEvent.keyboard('{ArrowDown}');
    expect(activeOption(input)).toBe(options[0]);
    await userEvent.keyboard('{ArrowUp}');
    expect(activeOption(input)).toBe(options[options.length - 1]);
    await userEvent.keyboard('{Home}');
    expect(activeOption(input)).toBe(options[0]);
    // The mouse moves the selection too.
    fireEvent.mouseMove(options[2] as HTMLElement);
    expect(activeOption(input)).toBe(options[2]);

    // The browser sends `cancel` on Escape.
    fireEvent(dialog, new Event('cancel', { cancelable: true }));
    expect(screen.queryByRole('dialog', { name: 'Search and jump to' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^Search/ })).toHaveFocus();
  });

  it('[REQ-076] Ctrl K does not open the search over another modal dialog', async () => {
    await renderApp();
    const modal = document.createElement('div');
    modal.setAttribute('role', 'dialog');
    modal.setAttribute('aria-modal', 'true');
    document.body.append(modal);
    await userEvent.keyboard('{Control>}k{/Control}');
    expect(screen.queryByRole('dialog', { name: 'Search and jump to' })).not.toBeInTheDocument();
    modal.remove();
    // The shared Dialog is a native modal <dialog>.
    const native = document.createElement('dialog');
    native.setAttribute('open', '');
    document.body.append(native);
    await userEvent.keyboard('{Control>}k{/Control}');
    expect(screen.queryByRole('dialog', { name: 'Search and jump to' })).not.toBeInTheDocument();
    native.remove();
    await userEvent.keyboard('{Control>}k{/Control}');
    expect(await screen.findByRole('dialog', { name: 'Search and jump to' })).toBeInTheDocument();
  });

  it('[REQ-083] opens a result on a click and closes on a click outside the box', async () => {
    const router = await renderApp();
    let dialog = await openPalette();
    await userEvent.click(await within(dialog).findByRole('option', { name: 'Team Hours' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/dashboards/d1'));

    dialog = await openPalette();
    // A click on the scrim lands on the dialog element itself; a click inside the box does not close it.
    fireEvent.click(within(dialog).getByRole('combobox'));
    expect(dialog).toBeInTheDocument();
    fireEvent.click(dialog);
    expect(screen.queryByRole('dialog', { name: 'Search and jump to' })).not.toBeInTheDocument();
  });

  it('[REQ-083] says so when nothing matches, and Enter then does nothing', async () => {
    const router = await renderApp();
    const dialog = await openPalette();
    await userEvent.type(within(dialog).getByRole('combobox'), 'zzz');
    expect(within(dialog).getByText('Nothing matches "zzz".')).toBeInTheDocument();
    expect(within(dialog).getByRole('status')).toHaveTextContent('0 results');
    expect(within(dialog).queryByRole('option')).not.toBeInTheDocument();
    await userEvent.keyboard('{ArrowDown}{Home}{End}{Enter}');
    expect(router.state.location.pathname).toBe('/metrics');
    expect(dialog).toBeInTheDocument();
  });

  it('[REQ-083] a user without the Management role searches the pages only', async () => {
    await renderApp(['admin']);
    const dialog = await openPalette();
    expect(within(dialog).getByRole('group', { name: 'Pages' })).toBeInTheDocument();
    expect(within(dialog).queryByRole('group', { name: 'Clients' })).not.toBeInTheDocument();
    expect(within(dialog).queryByRole('group', { name: 'Dashboards' })).not.toBeInTheDocument();
    // The client list and the dashboard list are Management endpoints: the search must not call them for another role.
    const urls = vi.mocked(fetch).mock.calls.map((c) => c[0]);
    expect(urls).not.toContain('/api/clients');
    expect(urls).not.toContain('/api/dashboards');
  });

  it('[REQ-076] has no axe violations when open', async () => {
    await renderApp();
    const dialog = await openPalette();
    await within(dialog).findByRole('group', { name: 'Clients' });
    expect((await axe(dialog)).violations).toEqual([]);
  });
});
