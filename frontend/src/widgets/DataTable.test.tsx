import { vi } from 'vitest';
import { render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { DataTable, compareCells, exportFileName } from './DataTable';
import type { QueryResult } from './types';

const apiFetch = vi.fn();
const apiJson = vi.fn();
vi.mock('@/api/client', () => ({
  apiFetch: (...args: unknown[]) => apiFetch(...args),
  apiJson: (...args: unknown[]) => apiJson(...args),
}));

const teams = ['Alpha', 'Beta', 'Gamma'];
const data: QueryResult = {
  columns: ['Team', 'Hours'],
  rows: Array.from({ length: 25 }, (_, i) => [`${teams[i % 3]} ${i}`, 100 - i]),
};
const grouped: QueryResult = {
  columns: ['Team', 'Hours'],
  rows: [
    ['Alpha', 5],
    ['Beta', 7],
    ['Alpha', 9],
  ],
};
const bodyRows = () => within(screen.getAllByRole('rowgroup')[1]).getAllByRole('row');
const firstCells = () => bodyRows().map((r) => within(r).getAllByRole('cell')[0].textContent);

beforeEach(() => {
  apiFetch.mockReset();
  apiJson.mockReset();
});

describe('DataTable', () => {
  it('[REQ-076] the header cells follow the Artifact table style', () => {
    render(<DataTable data={data} caption="Hours" />);
    expect(screen.getByRole('columnheader', { name: /Team/ })).toHaveClass('h-9.5', 'font-mono', 'text-overline', 'uppercase', 'text-text-muted');
  });

  it('[REQ-025] pages the rows and moves with the page buttons', async () => {
    render(<DataTable data={data} caption="Hours" />);
    expect(bodyRows()).toHaveLength(10);
    expect(screen.getByText('Page 1 of 3')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Next page' }));
    expect(screen.getByText('Page 2 of 3')).toBeInTheDocument();
    expect(firstCells()[0]).toBe('Beta 10');
    await userEvent.click(screen.getByRole('button', { name: 'Previous page' }));
    expect(screen.getByRole('button', { name: 'Previous page' })).toBeDisabled();
  });

  it('[REQ-025] sorts by a column and sets aria-sort', async () => {
    render(<DataTable data={grouped} caption="Hours" />);
    const header = screen.getByRole('columnheader', { name: /Hours/ });
    // A numeric column sorts largest first on the first click.
    await userEvent.click(within(header).getByRole('button'));
    expect(header).toHaveAttribute('aria-sort', 'descending');
    expect(bodyRows().map((r) => within(r).getAllByRole('cell')[1].textContent)).toEqual(['9', '7', '5']);
    await userEvent.click(within(header).getByRole('button'));
    expect(header).toHaveAttribute('aria-sort', 'ascending');
    expect(bodyRows().map((r) => within(r).getAllByRole('cell')[1].textContent)).toEqual(['5', '7', '9']);
  });

  it('[REQ-025] filters the rows, shows a message when none match and returns to page 1', async () => {
    render(<DataTable data={data} caption="Hours" />);
    await userEvent.click(screen.getByRole('button', { name: 'Next page' }));
    await userEvent.type(screen.getByRole('searchbox', { name: 'Filter rows' }), 'gamma 2');
    expect(firstCells()).toEqual(['Gamma 2', 'Gamma 20', 'Gamma 23']);
    expect(screen.queryByRole('navigation')).toBeNull();
    await userEvent.clear(screen.getByRole('searchbox', { name: 'Filter rows' }));
    await userEvent.type(screen.getByRole('searchbox', { name: 'Filter rows' }), 'nothing');
    expect(screen.getByText('No rows match the filter.')).toBeInTheDocument();
  });

  it('[REQ-025] groups by a column and expands a group', async () => {
    render(<DataTable data={grouped} caption="Hours" />);
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Group by' }), '0');
    expect(bodyRows()).toHaveLength(2);
    const alpha = screen.getByRole('button', { name: 'Alpha (2)' });
    expect(alpha).toHaveAttribute('aria-expanded', 'false');
    expect(alpha).toHaveTextContent('Alpha (2)');
    await userEvent.click(alpha);
    expect(alpha).toHaveAttribute('aria-expanded', 'true');
    expect(bodyRows()).toHaveLength(4);
  });

  it('[REQ-025] sorts the clicked column while the table is grouped', async () => {
    render(<DataTable data={grouped} caption="Hours" />);
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Group by' }), '1');
    await userEvent.click(within(screen.getByRole('columnheader', { name: 'Team' })).getByRole('button'));
    expect(screen.getByRole('columnheader', { name: 'Team' })).toHaveAttribute('aria-sort', 'ascending');
    expect(screen.getByRole('columnheader', { name: 'Hours' })).not.toHaveAttribute('aria-sort');
    expect(screen.getAllByRole('columnheader').map((h) => h.textContent)).toEqual(['Team', 'Hours']);
  });

  it('[REQ-025] goes back to the first page when new data has fewer rows', async () => {
    const { rerender } = render(<DataTable data={data} caption="Hours" />);
    await userEvent.click(screen.getByRole('button', { name: 'Next page' }));
    await userEvent.click(screen.getByRole('button', { name: 'Next page' }));
    expect(screen.getByText('Page 3 of 3')).toBeInTheDocument();
    rerender(<DataTable data={{ columns: data.columns, rows: data.rows.slice(0, 12) }} caption="Hours" />);
    expect(await screen.findByText('Page 1 of 2')).toBeInTheDocument();
    expect(screen.queryByText('No rows match the filter.')).toBeNull();
  });

  it('[REQ-025] exports with the query and the global filters', async () => {
    apiFetch.mockResolvedValue({ ok: true, blob: async () => new Blob(['a']) });
    URL.createObjectURL = vi.fn(() => 'blob:x');
    const order: string[] = [];
    URL.revokeObjectURL = vi.fn(() => void order.push('revoke'));
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => void order.push('click'));
    const request = {
      query: { metric: 'hours' },
      globalFilters: { dateFrom: '2026-01-01' },
    };
    render(<DataTable data={grouped} caption="Hours" exportRequest={request} />);
    await userEvent.click(screen.getByRole('button', { name: 'Export CSV' }));
    expect(apiFetch).toHaveBeenCalledWith(
      '/api/query/export',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify(request),
      }),
    );
    expect(click).toHaveBeenCalled();
    // The object URL is revoked after the click, so the download can start.
    await vi.waitFor(() => expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:x'), { timeout: 3000 });
    expect(order).toEqual(['click', 'revoke']);
    click.mockRestore();
  });

  it('[REQ-025] sends the table filter and the sort with the export request', async () => {
    apiFetch.mockResolvedValue({ ok: true, blob: async () => new Blob(['a']) });
    URL.createObjectURL = vi.fn(() => 'blob:x');
    URL.revokeObjectURL = vi.fn();
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);
    const request = { query: { metric: 'hours' }, globalFilters: {} };
    render(<DataTable data={grouped} caption="Hours" exportRequest={request} />);
    const body = () => JSON.parse(apiFetch.mock.calls.at(-1)?.[1].body as string);
    await userEvent.type(screen.getByRole('searchbox', { name: 'Filter rows' }), 'alp');
    // A number column sorts descending on the first click.
    await userEvent.click(screen.getByRole('button', { name: 'Hours' }));
    await userEvent.click(screen.getByRole('button', { name: 'Export CSV' }));
    expect(body()).toEqual({ ...request, tableFilter: 'alp', sort: { column: 'Hours', direction: 'desc' } });
    await userEvent.click(screen.getByRole('button', { name: 'Team' }));
    await userEvent.click(screen.getByRole('button', { name: 'Export CSV' }));
    expect(body().sort).toEqual({ column: 'Team', direction: 'asc' });
    click.mockRestore();
  });

  it('[REQ-025] adds the link to the page for the click and removes it, and keeps the URL for one second', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    apiFetch.mockResolvedValue({ ok: true, blob: async () => new Blob(['a']) });
    URL.createObjectURL = vi.fn(() => 'blob:x');
    URL.revokeObjectURL = vi.fn();
    let attached = false;
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
      attached = document.body.contains(this);
    });
    render(<DataTable data={grouped} caption="Hours" exportRequest={{ query: {}, globalFilters: {} }} />);
    await userEvent.click(screen.getByRole('button', { name: 'Export CSV' }));
    await vi.waitFor(() => expect(click).toHaveBeenCalled());
    expect(attached).toBe(true);
    expect(document.querySelector('a[download]')).toBeNull();
    vi.advanceTimersByTime(900);
    expect(URL.revokeObjectURL).not.toHaveBeenCalled();
    vi.advanceTimersByTime(200);
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:x');
    vi.useRealTimers();
    click.mockRestore();
  });

  it('[REQ-025] builds a safe file name from the widget title', () => {
    expect(exportFileName('Hours / client: A&B')).toBe('Hours - client- A-B.csv');
    expect(exportFileName('Stunden_2026-Q1 Übersicht')).toBe('Stunden_2026-Q1 Übersicht.csv');
    expect(exportFileName('')).toBe('export.csv');
  });

  it('[REQ-025] sorts every column in the order of the CSV export (same rows as the backend test)', async () => {
    // Copied from backend/tests/metrics/test_csv_export.py (_NATURAL, _ROWS).
    const natural = ['x10', 'X2', '10ab', '1a2b', 'b', null, 'A', true, 3.5, -1] as never[];
    const sorted = (dir: 'asc' | 'desc') =>
      [...natural].sort((a, b) => (a === null ? 1 : b === null ? -1 : compareCells(a, b) * (dir === 'asc' ? 1 : -1)));
    expect(sorted('asc')).toEqual([-1, 3.5, '1a2b', '10ab', 'A', 'b', true, 'X2', 'x10', null]);
    expect(sorted('desc')).toEqual(['x10', 'X2', true, 'b', 'A', '10ab', '1a2b', 3.5, -1, null]);

    const rows = [
      ['Acme', 1.5],
      ['acme Two', 10],
      ['Beta', null],
      ['Zed', 15],
    ];
    render(<DataTable data={{ columns: ['Name', 'Hours'], rows }} caption="Hours" />);
    const hours = () => bodyRows().map((r) => within(r).getAllByRole('cell')[1].textContent);
    await userEvent.click(screen.getByRole('button', { name: 'Hours' }));
    expect(hours()).toEqual(['15', '10', '1.5', '']);
    await userEvent.click(screen.getByRole('button', { name: 'Hours' }));
    expect(hours()).toEqual(['1.5', '10', '15', '']);
    await userEvent.click(screen.getByRole('button', { name: 'Name' }));
    expect(firstCells()).toEqual(['Acme', 'acme Two', 'Beta', 'Zed']);
  });

  it('[REQ-025] shows an alert when the export fails and hides the button without a request', async () => {
    apiFetch.mockResolvedValue({ ok: false });
    const { unmount } = render(
      <DataTable data={grouped} caption="Hours" exportRequest={{ query: {}, globalFilters: {} }} />,
    );
    await userEvent.click(screen.getByRole('button', { name: 'Export CSV' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('The export failed');
    expect(screen.getByRole('button', { name: 'Export CSV' })).toBeEnabled();
    unmount();
    render(<DataTable data={grouped} caption="Hours" />);
    expect(screen.queryByRole('button', { name: 'Export CSV' })).toBeNull();
  });

  it('[REQ-028] a row shows the name and opens its records with the row key, also after a sort', async () => {
    const onSelect = vi.fn();
    const named: QueryResult = {
      columns: ['team', 'hours'],
      rows: [
        ['Beta', 7],
        ['Alpha', 5],
        ['No team', 1],
      ],
      rowKeys: ['id-beta', 'id-alpha', null],
    };
    render(<DataTable data={named} caption="Hours" drill={{ onSelect, clientDimension: false }} />);
    // The column names of the API show as headings.
    expect(screen.getByRole('columnheader', { name: 'Team' })).toBeInTheDocument();
    expect(screen.getByRole('columnheader', { name: 'Hours' })).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Team' }));
    expect(firstCells()[0]).toBe('Alpha');
    await userEvent.click(screen.getByRole('button', { name: 'Show records for Alpha' }));
    expect(onSelect).toHaveBeenCalledWith('id-alpha', 'Alpha');
    // A row without a key has nothing to open.
    expect(screen.queryByRole('button', { name: 'Show records for No team' })).not.toBeInTheDocument();
    expect(screen.getByText('No team')).toBeInTheDocument();
  });

  it('[REQ-025] shows the empty state without rows', () => {
    render(<DataTable data={{ columns: ['A'], rows: [] }} caption="Hours" />);
    expect(screen.getByText('No data yet')).toBeInTheDocument();
  });

  it('[REQ-076] every control works with the keyboard and has an accessible name', async () => {
    const { container } = render(<DataTable data={data} caption="Hours" />);
    await userEvent.tab();
    expect(screen.getByRole('searchbox', { name: 'Filter rows' })).toHaveFocus();
    await userEvent.tab();
    expect(screen.getByRole('combobox', { name: 'Group by' })).toHaveFocus();
    await userEvent.tab();
    expect(screen.getByRole('button', { name: 'Team' })).toHaveFocus();
    await userEvent.keyboard('{Enter}');
    expect(screen.getByRole('columnheader', { name: 'Team' })).toHaveAttribute('aria-sort', 'ascending');
    await userEvent.tab();
    await userEvent.tab();
    expect(screen.getByRole('button', { name: 'Next page' })).toHaveFocus();
    await userEvent.keyboard('{Enter}');
    expect(screen.getByText('Page 2 of 3')).toBeInTheDocument();
    expect((await axe(container)).violations).toEqual([]);
  });
});

describe('DataTable server mode', () => {
  const large: QueryResult = {
    columns: ['Team', 'Hours'],
    rows: Array.from({ length: 12 }, (_, i) => [`Row ${i}`, i]),
    totalRows: 1500,
  };
  const pageOf = (label: string) => ({
    results: [{ rows: Array.from({ length: 10 }, (_, i) => [`${label} ${i}`, i]), totalRows: 1500 }],
  });
  const globalFilters = { dateFrom: '2026-01-01' };
  const renderLarge = (filters: object = globalFilters) => {
    const client = new QueryClient();
    const ui = (f: object) => (
      <QueryClientProvider client={client}>
        <DataTable
          data={large}
          caption="Hours"
          widgetId="w1"
          exportRequest={{ query: { metric: 'hours' }, globalFilters: f }}
        />
      </QueryClientProvider>
    );
    const view = render(ui(filters));
    return { container: view.container, rerender: (f: object) => view.rerender(ui(f)) };
  };
  const lastTable = () => JSON.parse(apiJson.mock.calls.at(-1)![1].body).items[0].table;

  it('[REQ-025] asks the API for page 2 and shows the rows of the API', async () => {
    apiJson.mockResolvedValue(pageOf('Server'));
    renderLarge();
    await waitFor(() => expect(firstCells()[0]).toBe('Server 0'));
    await userEvent.click(screen.getByRole('button', { name: 'Next page' }));
    expect(await screen.findByText('Page 2 of 150')).toBeInTheDocument();
    await waitFor(() => expect(lastTable()).toEqual({ page: 2, pageSize: 10 }));
    expect(firstCells()[0]).toBe('Server 0');
    const body = JSON.parse(apiJson.mock.calls.at(-1)![1].body);
    expect(body.items[0]).toMatchObject({ widgetId: 'w1', query: { metric: 'hours' } });
    expect(body.globalFilters).toEqual(globalFilters);
  });

  it('[REQ-025] sorts on the server with the column name and goes back to page 1', async () => {
    apiJson.mockResolvedValue(pageOf('Server'));
    renderLarge();
    await waitFor(() => expect(firstCells()[0]).toBe('Server 0'));
    await userEvent.click(screen.getByRole('button', { name: 'Next page' }));
    await screen.findByText('Page 2 of 150');
    await userEvent.click(within(screen.getByRole('columnheader', { name: /Hours/ })).getByRole('button'));
    await waitFor(() =>
      expect(lastTable()).toEqual({ page: 1, pageSize: 10, sort: { column: 'Hours', direction: 'desc' } }),
    );
    expect(screen.getByRole('columnheader', { name: /Hours/ })).toHaveAttribute('aria-sort', 'descending');
  });

  it('[REQ-025] sends the filter text once, after 300 ms without a key press', async () => {
    apiJson.mockResolvedValue(pageOf('Server'));
    renderLarge();
    await waitFor(() => expect(firstCells()[0]).toBe('Server 0'));
    const before = apiJson.mock.calls.length;
    await userEvent.type(screen.getByRole('searchbox', { name: 'Filter rows' }), 'abc');
    await waitFor(() => expect(lastTable()).toEqual({ page: 1, pageSize: 10, filter: 'abc' }), { timeout: 3000 });
    expect(apiJson.mock.calls.length).toBe(before + 1);
  });

  it('[REQ-025] goes back to page 1 and sends the new global filters', async () => {
    apiJson.mockResolvedValue(pageOf('Server'));
    const { rerender } = renderLarge();
    await waitFor(() => expect(firstCells()[0]).toBe('Server 0'));
    await userEvent.click(screen.getByRole('button', { name: 'Next page' }));
    await screen.findByText('Page 2 of 150');
    rerender({ dateFrom: '2026-02-01' });
    await waitFor(() => expect(lastTable().page).toBe(1));
    expect(screen.getByText('Page 1 of 150')).toBeInTheDocument();
    expect(JSON.parse(apiJson.mock.calls.at(-1)![1].body).globalFilters).toEqual({ dateFrom: '2026-02-01' });
  });

  it('[REQ-076] disables grouping with a reason and keeps the focus on the used control', async () => {
    apiJson.mockResolvedValue(pageOf('Server'));
    const { container } = renderLarge();
    const group = screen.getByRole('combobox', { name: 'Group by' });
    expect(group).toBeDisabled();
    expect(group).toHaveAccessibleDescription(/not available for a table with more than 1,000 rows/);
    await waitFor(() => expect(firstCells()[0]).toBe('Server 0'));
    const next = screen.getByRole('button', { name: 'Next page' });
    next.focus();
    await userEvent.keyboard('{Enter}');
    await screen.findByText('Page 2 of 150');
    expect(next).toHaveFocus();
    const sortButton = within(screen.getByRole('columnheader', { name: /Hours/ })).getByRole('button');
    sortButton.focus();
    await userEvent.keyboard(' ');
    await waitFor(() => expect(lastTable().sort).toBeDefined());
    expect(sortButton).toHaveFocus();
    expect((await axe(container)).violations).toEqual([]);
  });

  it('[REQ-025] shows an alert with Retry after a failed page request, never the rows of another page', async () => {
    apiJson.mockResolvedValueOnce(pageOf('Server'));
    renderLarge();
    await waitFor(() => expect(firstCells()[0]).toBe('Server 0'));
    apiJson.mockRejectedValueOnce(new Error('boom'));
    await userEvent.click(screen.getByRole('button', { name: 'Next page' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not load this page of the table');
    expect(screen.queryByText('Server 0')).toBeNull();
    apiJson.mockResolvedValueOnce(pageOf('Again'));
    await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
    await waitFor(() => expect(firstCells()[0]).toBe('Again 0'));
    expect(screen.queryByRole('alert')).toBeNull();
    await waitFor(() => expect(screen.getByRole('table').closest('[tabindex="-1"]')).toHaveFocus());
  });

  it('[REQ-025] does not show the stand-in rows after a failed first page', async () => {
    apiJson.mockRejectedValue(new Error('boom'));
    renderLarge();
    expect(await screen.findByRole('alert')).toBeInTheDocument();
    expect(screen.queryByText('Row 0')).toBeNull();
  });

  it('[REQ-025] stays on the page after the filter debounce when the text did not change, and a global filter change resets it', async () => {
    apiJson.mockResolvedValue(pageOf('Server'));
    const { rerender } = renderLarge();
    await waitFor(() => expect(firstCells()[0]).toBe('Server 0'));
    await userEvent.click(screen.getByRole('button', { name: 'Next page' }));
    await screen.findByText('Page 2 of 150');
    await new Promise((r) => setTimeout(r, 400));
    expect(screen.getByText('Page 2 of 150')).toBeInTheDocument();
    rerender({ dateFrom: '2026-02-01' });
    await waitFor(() => expect(screen.getByText('Page 1 of 150')).toBeInTheDocument());
  });

  it('[REQ-025] sends the trimmed filter to the page request and to the CSV export', async () => {
    apiJson.mockResolvedValue(pageOf('Server'));
    apiFetch.mockResolvedValue({ ok: true, blob: async () => new Blob(['x']) });
    URL.createObjectURL = vi.fn(() => 'blob:x');
    URL.revokeObjectURL = vi.fn();
    renderLarge();
    await waitFor(() => expect(firstCells()[0]).toBe('Server 0'));
    await userEvent.type(screen.getByRole('searchbox', { name: 'Filter rows' }), '  abc  ');
    await waitFor(() => expect(lastTable().filter).toBe('abc'), { timeout: 3000 });
    await userEvent.click(screen.getByRole('button', { name: 'Export CSV' }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalled());
    expect(JSON.parse(apiFetch.mock.calls[0][1].body).tableFilter).toBe('abc');
  });

  it('[REQ-028] a page of the API opens the records with the row keys of that page', async () => {
    const onSelect = vi.fn();
    apiJson.mockResolvedValue({ results: [{ rows: [['Platform', 3]], rowKeys: ['id-platform'], totalRows: 1500 }] });
    render(
      <QueryClientProvider client={new QueryClient()}>
        <DataTable
          data={{ ...large, rowKeys: large.rows.map((_, i) => `id-${i}`) }}
          caption="Hours"
          widgetId="w1"
          exportRequest={{ query: { metric: 'hours' }, globalFilters }}
          drill={{ onSelect, clientDimension: false }}
        />
      </QueryClientProvider>,
    );
    await userEvent.click(await screen.findByRole('button', { name: 'Show records for Platform' }));
    expect(onSelect).toHaveBeenCalledWith('id-platform', 'Platform');
  });

  it('[REQ-025] keeps the browser mode and sends no request for a small result', async () => {
    render(
      <DataTable
        data={{ ...data, totalRows: data.rows.length }}
        caption="Hours"
        widgetId="w1"
        exportRequest={{ query: {}, globalFilters: {} }}
      />,
    );
    expect(screen.getByRole('combobox', { name: 'Group by' })).toBeEnabled();
    expect(apiJson).not.toHaveBeenCalled();
  });
});
