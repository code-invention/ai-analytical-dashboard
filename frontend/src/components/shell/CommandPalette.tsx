import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from 'react';
import { useNavigate } from '@tanstack/react-router';
import { Building2, CornerDownLeft, LayoutDashboard, Search, type LucideIcon } from 'lucide-react';
import type { Me } from '@/api/me';
import { Kbd } from '@/components/ui/kbd';
import { useClientList } from '@/features/client360/api';
import { useDashboards } from '@/features/dashboards/api';
import { cn } from '@/lib/utils';
import { dashboardStrings as ds, strings as s } from '@/strings';
import { navItems } from './nav';

interface Item {
  id: string;
  group: string;
  label: string;
  icon: LucideIcon;
  open: () => void;
}

const MAX_PER_GROUP = 6;

// Dashboards and clients: only Management may call these endpoints, so the hooks live in their own component.
function useManagementItems(text: string, go: ReturnType<typeof useNavigate>): Item[] {
  const dashboards = useDashboards();
  const clients = useClientList('');
  return useMemo(() => {
    const match = (name: string) => name.toLowerCase().includes(text);
    const boards = (Array.isArray(dashboards.data) ? dashboards.data : [])
      // The Management Overview is a page of its own in the navigation. The dashboards of the apps are not.
      .filter((d) => !(d.prebuilt && d.title === ds.overviewTitle) && match(d.title))
      .slice(0, MAX_PER_GROUP)
      .map<Item>((d) => ({
        id: `dashboard-${d.id}`,
        group: s.searchDashboards,
        label: d.title,
        icon: LayoutDashboard,
        open: () => void go({ to: '/dashboards/$id', params: { id: d.id } }),
      }));
    const companies = (Array.isArray(clients.data) ? clients.data : [])
      .filter((c) => match(c.name))
      .slice(0, MAX_PER_GROUP)
      .map<Item>((c) => ({
        id: `client-${c.id}`,
        group: s.searchClients,
        label: c.name,
        icon: Building2,
        open: () => void go({ to: '/clients/$id', params: { id: c.id } }),
      }));
    return [...boards, ...companies];
  }, [dashboards.data, clients.data, text, go]);
}

function usePageItems(user: Me, text: string, go: ReturnType<typeof useNavigate>): Item[] {
  return useMemo(
    () =>
      navItems
        .filter((i) => (i.visible?.(user) ?? true) && i.label.toLowerCase().includes(text))
        .map<Item>((i) => ({
          id: `page-${i.to}`,
          group: s.searchPages,
          label: i.label,
          icon: i.icon,
          open: () => void go({ to: i.to }),
        })),
    [user, text, go],
  );
}

function ResultList({
  items,
  active,
  listId,
  optionId,
  onHover,
  onOpen,
}: {
  items: Item[];
  active: number;
  listId: string;
  optionId: (index: number) => string;
  onHover: (index: number) => void;
  onOpen: (item: Item) => void;
}) {
  const groups = [...new Set(items.map((i) => i.group))];
  return (
    <div id={listId} role="listbox" aria-label={s.searchResults} className="max-h-96 overflow-y-auto p-2">
      {groups.map((group) => (
        <div key={group} role="group" aria-label={group} className="mb-1 last:mb-0">
          <p aria-hidden="true" className="px-2.5 pb-1 pt-2 font-mono text-overline uppercase text-text-muted">
            {group}
          </p>
          {items.map((item, index) => {
            if (item.group !== group) return null;
            const selected = index === active;
            const Icon = item.icon;
            return (
              // The input keeps the focus and aria-activedescendant names the option: the keyboard path is the
              // key handler of the input, so the option takes no focus and no key handler of its own.
              // eslint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/interactive-supports-focus
              <div
                key={item.id}
                id={optionId(index)}
                role="option"
                aria-selected={selected}
                onMouseMove={() => onHover(index)}
                onClick={() => onOpen(item)}
                className={cn(
                  'flex h-10 cursor-pointer items-center gap-3 rounded-md px-2.5 text-body',
                  selected ? 'bg-bg-brand-subtle text-info-fg' : 'text-text-primary',
                )}
              >
                <Icon aria-hidden="true" className={cn('size-4.5 shrink-0', selected ? 'text-info-fg' : 'text-text-muted')} strokeWidth={1.75} />
                <span className="min-w-0 flex-1 truncate">{item.label}</span>
                {selected && <CornerDownLeft aria-hidden="true" className="size-4 shrink-0" strokeWidth={1.75} />}
              </div>
            );
          })}
        </div>
      ))}
    </div>
  );
}

function Palette({ items, text, onText, onClose }: { items: Item[]; text: string; onText: (t: string) => void; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const [active, setActive] = useState(0);
  const baseId = useId();
  const listId = `${baseId}-list`;
  const optionId = (index: number) => `${baseId}-option-${index}`;
  // A new text gives a new list: the first result is the active one again.
  const current = Math.min(active, Math.max(items.length - 1, 0));

  const close = useRef(onClose);
  useEffect(() => {
    close.current = onClose;
  });

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (!el.open) el.showModal();
    inputRef.current?.focus();
    // A click on the scrim lands on the dialog element itself. Escape is the keyboard path.
    const onScrim = (e: MouseEvent) => {
      if (e.target === el) close.current();
    };
    el.addEventListener('click', onScrim);
    return () => el.removeEventListener('click', onScrim);
  }, []);

  useEffect(() => {
    document.getElementById(`${baseId}-option-${current}`)?.scrollIntoView?.({ block: 'nearest' });
  }, [baseId, current]);

  const open = (item: Item) => {
    onClose();
    item.open();
  };

  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      if (items.length === 0) return;
      const step = e.key === 'ArrowDown' ? 1 : -1;
      setActive((current + step + items.length) % items.length);
    } else if (e.key === 'Home' && items.length > 0) {
      e.preventDefault();
      setActive(0);
    } else if (e.key === 'End' && items.length > 0) {
      e.preventDefault();
      setActive(items.length - 1);
    } else if (e.key === 'Enter') {
      e.preventDefault();
      const item = items[current];
      if (item) open(item);
    }
  };

  return (
    <dialog
      ref={ref}
      aria-label={s.searchTitle}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClose={onClose}
      className="mx-auto mt-[12vh] w-[36rem] max-w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-xl border border-border-default bg-bg-surface p-0 text-text-primary shadow-lg open:flex"
    >
      <div className="flex h-14 shrink-0 items-center gap-3 border-b border-border-subtle px-4">
        <Search aria-hidden="true" className="size-4.5 shrink-0 text-text-muted" strokeWidth={1.75} />
        <input
          ref={inputRef}
          type="text"
          role="combobox"
          aria-label={s.searchPlaceholder}
          aria-expanded={items.length > 0}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={items.length > 0 ? optionId(current) : undefined}
          placeholder={s.searchPlaceholder}
          value={text}
          maxLength={200}
          autoComplete="off"
          spellCheck={false}
          onChange={(e) => {
            onText(e.target.value);
            setActive(0);
          }}
          onKeyDown={onKeyDown}
          className="h-full min-w-0 flex-1 bg-transparent text-body-lg outline-none placeholder:text-text-muted"
        />
        <Kbd aria-hidden="true">Esc</Kbd>
      </div>
      {items.length > 0 ? (
        <ResultList items={items} active={current} listId={listId} optionId={optionId} onHover={setActive} onOpen={open} />
      ) : (
        <p id={listId} className="px-4 py-10 text-center text-body text-text-secondary">
          {s.searchNone(text.trim())}
        </p>
      )}
      <div className="flex shrink-0 items-center gap-4 border-t border-border-subtle bg-bg-subtle px-4 py-2 text-caption text-text-muted">
        <span aria-hidden="true" className="flex items-center gap-1.5">
          <Kbd>↑</Kbd>
          <Kbd>↓</Kbd>
          {s.searchHintMove}
        </span>
        <span aria-hidden="true" className="flex items-center gap-1.5">
          <Kbd>↵</Kbd>
          {s.searchHintOpen}
        </span>
        {/* The count is the only part a screen reader needs: it follows the typed text. */}
        <span role="status" className="ml-auto tabular-nums">
          {s.searchCount(items.length)}
        </span>
      </div>
    </dialog>
  );
}

function ManagementPalette({ user, onClose }: { user: Me; onClose: () => void }) {
  const go = useNavigate();
  const [text, setText] = useState('');
  const needle = text.trim().toLowerCase();
  const pages = usePageItems(user, needle, go);
  const records = useManagementItems(needle, go);
  return <Palette items={[...pages, ...records]} text={text} onText={setText} onClose={onClose} />;
}

function PagesPalette({ user, onClose }: { user: Me; onClose: () => void }) {
  const go = useNavigate();
  const [text, setText] = useState('');
  const pages = usePageItems(user, text.trim().toLowerCase(), go);
  return <Palette items={pages} text={text} onText={setText} onClose={onClose} />;
}

// An open modal: a native dialog (this search too) or a dialog box that marks itself as modal.
const MODAL = 'dialog[open], [role="dialog"][aria-modal="true"]';

// The search of the top bar: Ctrl K (or the button) opens a list of pages, dashboards and clients to jump to.
export function CommandPalette({ user }: { user: Me }) {
  const [open, setOpen] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const onKey = (e: globalThis.KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        // Not over another modal: on close, the focus would go to the Search button behind that modal.
        if (!document.querySelector(MODAL)) setOpen(true);
      }
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, []);

  const close = () => {
    setOpen(false);
    triggerRef.current?.focus();
  };

  return (
    <>
      <button
        ref={triggerRef}
        type="button"
        aria-haspopup="dialog"
        aria-keyshortcuts="Control+K"
        onClick={() => setOpen(true)}
        className="group flex h-9 w-72 items-center gap-2.5 rounded-md border border-border-default bg-bg-surface px-3 text-body text-text-muted shadow-xs transition-colors hover:border-border-strong hover:text-text-secondary"
      >
        <Search aria-hidden="true" className="size-4 shrink-0" strokeWidth={1.75} />
        <span className="flex-1 text-left">{s.searchOpen}</span>
        <Kbd aria-hidden="true">{s.searchShortcut}</Kbd>
      </button>
      {open &&
        (user.roles.includes('management') ? (
          <ManagementPalette user={user} onClose={close} />
        ) : (
          <PagesPalette user={user} onClose={close} />
        ))}
    </>
  );
}
