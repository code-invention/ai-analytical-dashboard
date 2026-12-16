import * as React from 'react';
import { cn } from '@/lib/utils';
import { Badge } from './badge';

export type TabItem = { id: string; label: string; count?: number };

type TabsProps = {
  tabs: TabItem[];
  value: string;
  onChange: (id: string) => void;
  'aria-label': string;
};

// Underline tabs with automatic activation and roving tabindex (WAI-ARIA tabs pattern).
export function Tabs({ tabs, value, onChange, 'aria-label': label }: TabsProps) {
  const refs = React.useRef<Record<string, HTMLButtonElement | null>>({});
  function onKeyDown(e: React.KeyboardEvent, index: number) {
    const last = tabs.length - 1;
    let next: number | null = null;
    if (e.key === 'ArrowRight') next = index === last ? 0 : index + 1;
    else if (e.key === 'ArrowLeft') next = index === 0 ? last : index - 1;
    else if (e.key === 'Home') next = 0;
    else if (e.key === 'End') next = last;
    if (next === null) return;
    e.preventDefault();
    const tab = tabs[next];
    if (!tab) return;
    onChange(tab.id);
    refs.current[tab.id]?.focus();
  }
  return (
    <div role="tablist" aria-label={label} className="flex gap-1 border-b border-border-default">
      {tabs.map((tab, i) => {
        const selected = tab.id === value;
        // Without a match the first tab stays reachable by keyboard.
        const focusable = selected || (i === 0 && !tabs.some((t) => t.id === value));
        return (
          <button
            key={tab.id}
            ref={(el) => {
              refs.current[tab.id] = el;
            }}
            type="button"
            role="tab"
            aria-selected={selected}
            tabIndex={focusable ? 0 : -1}
            onClick={() => onChange(tab.id)}
            onKeyDown={(e) => onKeyDown(e, i)}
            className={cn(
              '-mb-px inline-flex h-10 items-center gap-2 rounded-t-md border-b-2 px-3 text-label transition-colors',
              selected
                ? 'border-action-primary text-text-primary'
                : 'border-transparent text-text-secondary hover:bg-bg-muted hover:text-text-primary',
            )}
          >
            {tab.label}
            {tab.count !== undefined && <Badge kind="count">{tab.count}</Badge>}
          </button>
        );
      })}
    </div>
  );
}
