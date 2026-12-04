import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { axe } from 'jest-axe';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { setCsrfToken } from '@/api/client';
import type { DashboardWidget } from './api';
import { DashboardGrid } from './DashboardGrid';
import { applyAction } from './layout';

const widget = (id: string, title: string, x: number, y: number, w = 4, h = 3): DashboardWidget => ({
  id,
  x,
  y,
  spec: { spec_version: 1, type: 'kpi', title, query: {}, layout: { w, h } },
});

const widgets = [widget('w1', 'Hours billed', 0, 0), widget('w2', 'Open projects', 4, 0)];

let fetchMock: ReturnType<typeof vi.fn>;

beforeEach(() => {
  setCsrfToken('test-token');
  fetchMock = vi.fn(async () => new Response(null, { status: 204 }));
  vi.stubGlobal('fetch', fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

function renderGrid(editable: boolean, list = widgets) {
  const client = new QueryClient({
    defaultOptions: { mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <DashboardGrid
        dashboardId="d1"
        widgets={list}
        editable={editable}
        arrange={editable}
        renderWidget={(w) => <p>{`Content of ${w.spec.title}`}</p>}
      />
    </QueryClientProvider>,
  );
}

const savedBody = () => JSON.parse((fetchMock.mock.calls.at(-1)?.[1] as RequestInit).body as string);
const group = (title: string) => screen.getByRole('group', { name: `Layout controls for ${title}` });

it('[REQ-026] keyboard move right saves the new position through PUT layout', async () => {
  renderGrid(true);
  await userEvent.click(within(group('Hours billed')).getByRole('button', { name: 'Move right' }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalled());
  const [path, init] = fetchMock.mock.calls.at(-1) as [string, RequestInit];
  expect(path).toBe('/api/dashboards/d1/layout');
  expect(init.method).toBe('PUT');
  expect(savedBody()).toContainEqual({
    widgetId: 'w1',
    x: 1,
    y: 0,
    w: 4,
    h: 3,
  });
});

it('[REQ-026] keyboard resize saves the new size', async () => {
  renderGrid(true);
  await userEvent.click(within(group('Hours billed')).getByRole('button', { name: 'Make taller' }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalled());
  expect(savedBody()).toContainEqual({
    widgetId: 'w1',
    x: 0,
    y: 0,
    w: 4,
    h: 4,
  });
});

it('[REQ-026] a keyboard move that cannot happen saves nothing', async () => {
  renderGrid(true);
  await userEvent.click(within(group('Hours billed')).getByRole('button', { name: 'Move left' }));
  await userEvent.click(within(group('Hours billed')).getByRole('button', { name: 'Move up' }));
  expect(fetchMock).not.toHaveBeenCalled();
});

it('[REQ-026] [REQ-076] announces the new place and the save in a polite live region', async () => {
  renderGrid(true);
  await userEvent.click(within(group('Open projects')).getByRole('button', { name: 'Make wider' }));
  const status = screen.getByRole('status');
  expect(status).toHaveAttribute('aria-live', 'polite');
  await waitFor(() =>
    expect(status).toHaveTextContent('Open projects is at column 5, row 1, 5 wide, 3 high. Layout saved.'),
  );
});

it('[REQ-026] announces a failed save', async () => {
  fetchMock.mockResolvedValue(new Response(null, { status: 500 }));
  renderGrid(true);
  await userEvent.click(within(group('Hours billed')).getByRole('button', { name: 'Move right' }));
  await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Could not save the layout.'));
});

it('[REQ-026] a view-only dashboard shows no move or resize control', () => {
  renderGrid(false);
  expect(screen.getByText('Content of Hours billed')).toBeInTheDocument();
  expect(screen.queryByRole('group')).not.toBeInTheDocument();
  expect(screen.queryByRole('button')).not.toBeInTheDocument();
});

it('[REQ-026] shows an empty message when the dashboard has no widgets', () => {
  renderGrid(true, []);
  expect(screen.getByText('This dashboard has no widgets yet.')).toBeInTheDocument();
});

it('[REQ-076] the grid has no axe violation and every control is a named button', async () => {
  const { container } = renderGrid(true);
  expect(screen.getAllByRole('button')).toHaveLength(16);
  expect((await axe(container, { rules: { region: { enabled: false } } })).violations).toEqual([]);
});

const base = [
  { i: 'a', x: 0, y: 0, w: 4, h: 2 },
  { i: 'b', x: 4, y: 0, w: 4, h: 2 },
  { i: 'c', x: 0, y: 2, w: 4, h: 2 },
];
const at = (layout: ReturnType<typeof applyAction>, id: string) => layout.find((l) => l.i === id);

it('[REQ-026] moving onto another widget pushes it and keeps the layout free of overlap', () => {
  const next = applyAction(base, 'a', 'moveRight');
  expect(at(next, 'a')).toMatchObject({ x: 1, y: 0 });
  for (const p of next)
    for (const q of next)
      if (p.i !== q.i) expect(p.x < q.x + q.w && q.x < p.x + p.w && p.y < q.y + q.h && q.y < p.y + p.h).toBe(false);
});

it('[REQ-026] move and resize stay inside the 12 column grid', () => {
  const right = applyAction([{ i: 'a', x: 8, y: 0, w: 4, h: 2 }], 'a', 'moveRight');
  expect(at(right, 'a')?.x).toBe(8);
  const wide = applyAction([{ i: 'a', x: 8, y: 0, w: 4, h: 2 }], 'a', 'wider');
  expect(at(wide, 'a')?.w).toBe(4);
  const small = applyAction([{ i: 'a', x: 0, y: 0, w: 1, h: 1 }], 'a', 'narrower');
  expect(at(small, 'a')).toMatchObject({ w: 1, h: 1 });
  const flat = applyAction([{ i: 'a', x: 0, y: 0, w: 1, h: 1 }], 'a', 'shorter');
  expect(at(flat, 'a')?.h).toBe(1);
});

it('[REQ-026] an unknown widget id leaves the layout as it is', () => {
  expect(applyAction(base, 'zzz', 'moveDown')).toBe(base);
});

it('[REQ-026] encodes the dashboard id in the layout path', async () => {
  const client = new QueryClient({
    defaultOptions: { mutations: { retry: false } },
  });
  render(
    <QueryClientProvider client={client}>
      <DashboardGrid
        dashboardId="../x"
        widgets={widgets}
        editable
        arrange
        renderWidget={(w) => <p>{w.spec.title}</p>}
      />
    </QueryClientProvider>,
  );
  await userEvent.click(within(group('Hours billed')).getByRole('button', { name: 'Move right' }));
  await waitFor(() => expect(fetchMock).toHaveBeenCalled());
  expect(fetchMock.mock.calls.at(-1)?.[0]).toBe('/api/dashboards/..%2Fx/layout');
});

it('[REQ-026] sends layout saves one at a time, in order', async () => {
  let release!: () => void;
  const gate = new Promise<void>((r) => (release = r));
  let active = 0;
  let maxActive = 0;
  fetchMock.mockImplementation(async () => {
    active++;
    maxActive = Math.max(maxActive, active);
    await gate;
    active--;
    return new Response(null, { status: 204 });
  });
  renderGrid(true);
  const right = within(group('Hours billed')).getByRole('button', {
    name: 'Move right',
  });
  await userEvent.click(right);
  await userEvent.click(right);
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
  expect(maxActive).toBe(1);
  release();
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  expect(savedBody()).toContainEqual({
    widgetId: 'w1',
    x: 2,
    y: 0,
    w: 4,
    h: 3,
  });
  expect(maxActive).toBe(1);
});

it('[REQ-033] an editable grid without Arrange shows no layout button', () => {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <DashboardGrid dashboardId="d1" widgets={widgets} editable renderWidget={(w) => <p>{w.spec.title}</p>} />
    </QueryClientProvider>,
  );
  expect(screen.getByRole('article', { name: 'Hours billed' })).toBeInTheDocument();
  expect(screen.queryByRole('button')).toBeNull();
});
