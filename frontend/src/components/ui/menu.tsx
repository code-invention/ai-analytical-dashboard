import { createContext, useContext, useEffect, useId, useRef, useState, type KeyboardEvent, type ReactNode } from 'react';
import { cn } from '@/lib/utils';

const MenuContext = createContext<{ close: () => void }>({ close: () => {} });

interface MenuProps {
  // Accessible name of the trigger button.
  label: string;
  trigger: ReactNode;
  // Static info above the items (for example the user name); not part of the menu items.
  header?: ReactNode;
  // Content below the menu that is not a menu item, for example an error alert.
  footer?: ReactNode;
  children: ReactNode;
  triggerClassName?: string;
}

// Menu button pattern: Enter, Space or ArrowDown opens it, arrows move, Esc closes and returns focus to the trigger.
export function Menu({ label, trigger, header, footer, children, triggerClassName }: MenuProps) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const menuId = useId();

  const items = () => Array.from(menuRef.current?.querySelectorAll<HTMLElement>('[role="menuitem"]') ?? []);

  useEffect(() => {
    if (open) items()[0]?.focus();
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (e: PointerEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener('pointerdown', onPointerDown);
    return () => document.removeEventListener('pointerdown', onPointerDown);
  }, [open]);

  function close(returnFocus: boolean) {
    setOpen(false);
    if (returnFocus) triggerRef.current?.focus();
  }

  function onMenuKeyDown(e: KeyboardEvent) {
    const list = items();
    const index = list.indexOf(document.activeElement as HTMLElement);
    const move = (next: number) => {
      e.preventDefault();
      list[(next + list.length) % list.length]?.focus();
    };
    if (e.key === 'ArrowDown') move(index + 1);
    else if (e.key === 'ArrowUp') move(index - 1);
    else if (e.key === 'Home') move(0);
    else if (e.key === 'End') move(list.length - 1);
    else if (e.key === 'Escape') {
      e.preventDefault();
      close(true);
    } else if (e.key === 'Tab') close(false);
  }

  return (
    <div ref={rootRef} className="relative">
      <button
        ref={triggerRef}
        type="button"
        aria-label={label}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => setOpen((v) => !v)}
        onKeyDown={(e) => {
          if (e.key === 'ArrowDown') {
            e.preventDefault();
            setOpen(true);
          }
        }}
        className={cn('rounded-full', triggerClassName)}
      >
        {trigger}
      </button>
      {open && (
        <div
          className="absolute right-0 z-20 mt-2 w-60 origin-top-right animate-pop rounded-lg border border-border-default bg-bg-surface p-1 shadow-md"
        >
          {header}
          <div id={menuId} ref={menuRef} role="menu" tabIndex={-1} aria-label={label} onKeyDown={onMenuKeyDown}>
            <MenuContext.Provider value={{ close: () => close(true) }}>{children}</MenuContext.Provider>
          </div>
          {footer}
        </div>
      )}
    </div>
  );
}

interface MenuItemProps {
  onSelect: () => void;
  // The menu stays open when the action may fail and must show its error next to the item.
  keepOpen?: boolean;
  children: ReactNode;
}

export function MenuItem({ onSelect, keepOpen = false, children }: MenuItemProps) {
  const { close } = useContext(MenuContext);
  return (
    <button
      type="button"
      role="menuitem"
      tabIndex={-1}
      onClick={() => {
        onSelect();
        if (!keepOpen) close();
      }}
      className="flex h-8 w-full items-center gap-2 rounded-sm px-2 text-left text-body text-text-primary hover:bg-bg-subtle focus-visible:bg-bg-subtle [&>svg]:text-text-muted"
    >
      {children}
    </button>
  );
}
