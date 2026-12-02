import { useId, type ReactNode } from 'react';
import { gridStrings as s } from '@/strings';
import type { LayoutAction } from './layout';

const CONTROLS: { action: LayoutAction; label: string; symbol: string }[] = [
  { action: 'moveUp', label: s.moveUp, symbol: '↑' },
  { action: 'moveDown', label: s.moveDown, symbol: '↓' },
  { action: 'moveLeft', label: s.moveLeft, symbol: '←' },
  { action: 'moveRight', label: s.moveRight, symbol: '→' },
  { action: 'wider', label: s.wider, symbol: '↔+' },
  { action: 'narrower', label: s.narrower, symbol: '↔−' },
  { action: 'taller', label: s.taller, symbol: '↕+' },
  { action: 'shorter', label: s.shorter, symbol: '↕−' },
];

interface Props {
  title: string;
  children: ReactNode;
  // Undefined on a view-only dashboard: no layout control is rendered.
  onAction?: (action: LayoutAction) => void;
}

export function WidgetFrame({ title, children, onAction }: Props) {
  const titleId = useId();
  return (
    <article
      aria-labelledby={titleId}
      className="flex h-full flex-col rounded-lg border border-border-default bg-bg-surface p-4"
    >
      <div className="mb-2 flex items-center justify-between gap-2">
        <h2 id={titleId} className="text-heading-3">
          {title}
        </h2>
        {onAction && (
          <div role="group" aria-label={s.controlsLabel(title)} className="flex gap-1">
            {CONTROLS.map(({ action, label, symbol }) => (
              <button
                key={action}
                type="button"
                aria-label={label}
                title={label}
                onClick={() => onAction(action)}
                className="rounded-xs border border-border-control bg-bg-surface px-2 text-label text-text-primary hover:bg-bg-subtle"
              >
                <span aria-hidden="true">{symbol}</span>
              </button>
            ))}
          </div>
        )}
      </div>
      <div className="min-h-0 flex-1 overflow-auto">{children}</div>
    </article>
  );
}
