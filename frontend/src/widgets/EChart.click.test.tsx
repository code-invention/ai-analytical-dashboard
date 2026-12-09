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

const data = {
  columns: ['client', 'hours'],
  rows: [
    ['11111111-1111-4111-8111-111111111111', 12],
    [null, 3],
  ],
};

it('[REQ-028] a mouse click on a bar passes the dimension value of that bar', () => {
  const onSelect = vi.fn();
  render(<EChart type="bar" data={data} label="Bars" onSelect={onSelect} />);
  handlers.click({ dataIndex: 0 });
  expect(onSelect).toHaveBeenCalledWith('11111111-1111-4111-8111-111111111111');
});

it('[REQ-028] a click on a bar with a null value selects nothing', () => {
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
