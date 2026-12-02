import { cloneLayout, verticalCompactor, moveElement, type Layout } from 'react-grid-layout/core';

export const COLS = 12;
const MAX_H = 24;

export type LayoutAction =
  'moveUp' | 'moveDown' | 'moveLeft' | 'moveRight' | 'wider' | 'narrower' | 'taller' | 'shorter';

const clamp = (value: number, min: number, max: number) => Math.min(Math.max(value, min), max);

export const compactLayout = (layout: Layout): Layout => verticalCompactor.compact(layout, COLS);

// The keyboard goes through the same move and compact steps as a mouse drop, so both give one layout.
export function applyAction(layout: Layout, id: string, action: LayoutAction): Layout {
  const next = cloneLayout(layout);
  const item = next.find((l) => l.i === id);
  if (!item) return layout;
  switch (action) {
    case 'moveUp':
    case 'moveDown':
    case 'moveLeft':
    case 'moveRight': {
      const dx = action === 'moveRight' ? 1 : action === 'moveLeft' ? -1 : 0;
      const dy = action === 'moveDown' ? 1 : action === 'moveUp' ? -1 : 0;
      const x = clamp(item.x + dx, 0, COLS - item.w);
      const y = Math.max(item.y + dy, 0);
      moveElement(next, item, x, y, true, false, 'vertical', COLS);
      break;
    }
    case 'wider':
    case 'narrower':
      item.w = clamp(item.w + (action === 'wider' ? 1 : -1), 1, COLS - item.x);
      break;
    case 'taller':
    case 'shorter':
      item.h = clamp(item.h + (action === 'taller' ? 1 : -1), 1, MAX_H);
      break;
  }
  return compactLayout(next);
}

export const sameLayout = (a: Layout, b: Layout) =>
  a.length === b.length &&
  a.every((p) => {
    const q = b.find((l) => l.i === p.i);
    return q !== undefined && q.x === p.x && q.y === p.y && q.w === p.w && q.h === p.h;
  });
