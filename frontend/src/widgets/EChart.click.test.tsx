import { render } from '@testing-library/react';
import { expect, it, vi } from 'vitest';

const handlers: Record<string, (p: { dataIndex: number }) => void> = {};
const init = vi.fn();
const resize = vi.fn();

// A fake chart: jsdom has no pointer layout, so the test calls the click handler that EChart registers.
vi.mock('echarts/core', async (original) => ({
  ...(await original<typeof import('echarts/core')>()),
  init: (...args: unknown[]) => {
    init(...args);
    return {
      setOption: vi.fn(),
      dispose: vi.fn(),
      resize,
      on: (name: string, handler: (p: { dataIndex: number }) => void) => {
        handlers[name] = handler;
      },
    };
  },
}));

import EChart, { rankedHeight } from './EChart';

// The bars show names; the key of a row is the ID that the drill-down takes. "No team" has no ID.
const data = {
  columns: ['team', 'hours'],
  rows: [
    ['Platform', 12],
    ['No team', 3],
  ],
  rowKeys: ['11111111-1111-4111-8111-111111111111', null],
};

it('[REQ-028] a mouse click on a bar passes the key and the name of that bar', () => {
  const onSelect = vi.fn();
  render(<EChart type="bar" data={data} label="Bars" onSelect={onSelect} />);
  handlers.click({ dataIndex: 0 });
  expect(onSelect).toHaveBeenCalledWith('11111111-1111-4111-8111-111111111111', 'Platform');
});

it('[REQ-028] a result without row keys passes the first cell of the bar', () => {
  const onSelect = vi.fn();
  render(<EChart type="bar" data={{ columns: ['A', 'B'], rows: [['x', 1]] }} label="Bars" onSelect={onSelect} />);
  handlers.click({ dataIndex: 0 });
  expect(onSelect).toHaveBeenCalledWith('x', 'x');
});

it('[REQ-028] a click on a bar without a key selects nothing', () => {
  const onSelect = vi.fn();
  render(<EChart type="bar" data={data} label="Bars" onSelect={onSelect} />);
  handlers.click({ dataIndex: 1 });
  expect(onSelect).not.toHaveBeenCalled();
});

it('[REQ-028] a new onSelect callback does not re-create the chart and is the one that is called', () => {
  init.mockClear();
  const first = vi.fn();
  const second = vi.fn();
  const { rerender } = render(<EChart type="bar" data={data} label="Bars" onSelect={first} />);
  rerender(<EChart type="bar" data={data} label="Bars" onSelect={second} />);
  expect(init).toHaveBeenCalledTimes(1);
  handlers.click({ dataIndex: 0 });
  expect(first).not.toHaveBeenCalled();
  expect(second).toHaveBeenCalledTimes(1);
});

it('[REQ-028] a ranked chart sorts its bars by value, and a click still selects the row of that bar', () => {
  const onSelect = vi.fn();
  // The API sorts by name; the chart shows "Beta" first because it has more hours.
  const byName = { columns: ['team', 'hours'], rows: [['Alpha', 3], ['Beta', 12]], rowKeys: ['key-alpha', 'key-beta'] };
  render(<EChart type="bar" data={byName} label="Bars" onSelect={onSelect} />);
  handlers.click({ dataIndex: 0 });
  expect(onSelect).toHaveBeenCalledWith('key-beta', 'Beta');
});

it('[REQ-024] a chart that stands alone has a fixed height: 300 px, or the height of its ranked rows', () => {
  init.mockClear();
  const { container, rerender } = render(<EChart type="line" data={data} label="Line" />);
  expect(init.mock.calls[0]?.[2]).toMatchObject({ renderer: 'svg', height: 300 });
  expect(container.firstElementChild).toHaveStyle({ height: '300px' });
  rerender(<EChart type="bar" data={data} label="Bars" />);
  expect(init.mock.calls[1]?.[2]).toMatchObject({ height: rankedHeight(2) });
});

it('[REQ-024] in a dashboard widget the chart fills the widget and follows a change of its size', () => {
  init.mockClear();
  resize.mockClear();
  const sizes: Array<() => void> = [];
  vi.stubGlobal(
    'ResizeObserver',
    class {
      constructor(callback: () => void) {
        sizes.push(callback);
      }
      observe() {}
      disconnect() {}
    },
  );
  const { container, unmount } = render(<EChart type="line" data={data} label="Line" fill />);
  // The drawing is an absolute layer in a box that can shrink; jsdom has no layout, so the height falls back to 300.
  expect(container.firstElementChild).toHaveClass('relative', 'min-h-0', 'flex-1');
  expect(init.mock.calls[0]?.[2]).toMatchObject({ height: 300 });
  sizes[0]?.();
  expect(resize).toHaveBeenCalledWith(expect.objectContaining({ height: 300 }));
  unmount();

  const many = { columns: ['team', 'hours'], rows: Array.from({ length: 9 }, (_, i): [string, number] => [`Team ${i}`, i]) };
  const ranked = render(<EChart type="bar" data={many} label="Bars" fill />);
  // A ranked chart is never lower than its rows: a long list scrolls in the widget.
  expect(init.mock.calls[1]?.[2]).toMatchObject({ height: rankedHeight(9) });
  expect(ranked.container.firstElementChild).toHaveStyle({ minHeight: `${rankedHeight(9)}px` });
  vi.unstubAllGlobals();
});
