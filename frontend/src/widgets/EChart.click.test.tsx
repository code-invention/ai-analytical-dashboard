import { render } from '@testing-library/react';
import { expect, it, vi } from 'vitest';

const handlers: Record<string, (p: { dataIndex: number }) => void> = {};
const init = vi.fn();

// A fake chart: jsdom has no pointer layout, so the test calls the click handler that EChart registers.
vi.mock('echarts/core', async (original) => ({
  ...(await original<typeof import('echarts/core')>()),
  init: (...args: unknown[]) => {
    init(...args);
    return {
      setOption: vi.fn(),
      dispose: vi.fn(),
      on: (name: string, handler: (p: { dataIndex: number }) => void) => {
        handlers[name] = handler;
      },
    };
  },
}));

import EChart from './EChart';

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
