import { useEffect, useId, useRef, type ReactNode } from 'react';

interface Props {
  title: string;
  onClose: () => void;
  children: ReactNode;
  // `lg` is for a dialog that shows a list to choose from.
  size?: 'md' | 'lg';
}

// The button bar of a dialog: it runs to the edges of the dialog box.
export const dialogFooter =
  '-mx-6 -mb-6 flex justify-end gap-2 rounded-b-xl border-t border-border-subtle bg-bg-subtle px-6 py-3';

const FOCUSABLE = 'button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled)';

// Modal: Esc closes, Tab stays inside, focus returns to the opener on close.
export function Dialog({ title, onClose, children, size = 'md' }: Props) {
  const titleId = useId();
  const box = useRef<HTMLDivElement>(null);
  const close = useRef(onClose);
  useEffect(() => {
    close.current = onClose;
  });

  useEffect(() => {
    const node = box.current;
    if (!node) return;
    const opener = document.activeElement as HTMLElement | null;
    node.querySelector<HTMLElement>(FOCUSABLE)?.focus();

    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        // Marks the key as used, so a panel behind the dialog stays open.
        event.preventDefault();
        return close.current();
      }
      if (event.key !== 'Tab' || !node) return;
      const items = Array.from(node.querySelectorAll<HTMLElement>(FOCUSABLE));
      const [first, last] = [items[0], items[items.length - 1]];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last?.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first?.focus();
      }
    }
    node.addEventListener('keydown', onKeyDown);
    return () => {
      node.removeEventListener('keydown', onKeyDown);
      opener?.focus();
    };
  }, []);

  return (
    <div className="fixed inset-0 z-30 flex items-center justify-center bg-bg-inverse/45 p-4 backdrop-blur-xs">
      <div
        ref={box}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className={`max-h-full w-full animate-pop overflow-y-auto rounded-xl border border-border-default bg-bg-surface p-6 shadow-lg ${
          size === 'lg' ? 'max-w-140' : 'max-w-120'
        }`}
      >
        <h2 id={titleId} className="mb-4 text-heading-3">
          {title}
        </h2>
        {children}
      </div>
    </div>
  );
}
