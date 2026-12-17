import { useEffect, useId, useRef, useState, type KeyboardEvent, type ReactNode, type Ref, type RefObject } from 'react';
import { cn } from '@/lib/utils';
import { strings } from '@/strings';

interface DialogProps {
  open: boolean;
  // The heading. It names the dialog: a caller can show a short text and give the full name in an sr-only element.
  title: ReactNode;
  // Escape and the close button call this; the caller may ask for a confirmation before it sets `open` to false.
  // `reason` tells the Escape key from the close button: a caller may let Escape dismiss a confirmation and the button close.
  onRequestClose: (reason: 'escape' | 'button') => void;
  children: ReactNode;
  footer?: ReactNode;
  // A tile before the heading, for example a logo (the dialog pattern of the design system).
  icon?: ReactNode;
  // `lg` is for a dialog that shows a table; `xl` for a table with fields in its cells, so it fits without a sideways scroll.
  size?: 'md' | 'lg' | 'xl';
  // Lets the caller move the focus to the heading, for example on a step change.
  headingRef?: Ref<HTMLHeadingElement>;
  // The control that gets the first focus. Default: the heading, not the close button the browser would pick.
  initialFocus?: RefObject<HTMLElement | null>;
}

const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

// The heading gets its focus from a script. After a click the browser can still draw the focus ring there,
// and the heading then looks like a field. The ring shows only when the last input was a key (AIAD-418).
let pointerInput = false;
if (typeof document !== 'undefined') {
  document.addEventListener('pointerdown', () => (pointerInput = true), true);
  document.addEventListener('keydown', () => (pointerInput = false), true);
}

// Native modal <dialog>: the browser traps the focus and makes the page behind it inert.
// A flow inside it shows errors inline, not with useToast: the toast region is not in the top layer.
export function Dialog({ open, title, onRequestClose, children, footer, icon, size = 'md', headingRef, initialFocus }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const openerRef = useRef<HTMLElement | null>(null);
  const titleId = useId();
  const [quietHeading, setQuietHeading] = useState(false);
  const initialFocusRef = useRef(initialFocus);
  useEffect(() => {
    initialFocusRef.current = initialFocus;
  });
  const openRef = useRef(open);
  useEffect(() => {
    openRef.current = open;
  });

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (open && !el.open) {
      openerRef.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
      el.showModal();
      (initialFocusRef.current?.current ?? document.getElementById(titleId))?.focus();
    } else if (!open && el.open) {
      el.close();
      openerRef.current?.focus();
      openerRef.current = null;
    }
  }, [open, titleId]);

  // The dialog closes with the page too: give the focus back to the opener.
  useEffect(
    () => () => {
      openerRef.current?.focus();
    },
    [],
  );

  // A body that scrolls and holds nothing to focus (text only, for example at 200% zoom) gets a tab stop,
  // so the keyboard can scroll it (WCAG 2.1.1). Step content changes its own state with no render of the
  // dialog, so the check follows the body itself: its size, its content and the window.
  const bodyRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const body = bodyRef.current;
    if (!body) return;
    const check = () => {
      const scrollOnly = body.scrollHeight > body.clientHeight && !body.querySelector(FOCUSABLE);
      if (scrollOnly === body.hasAttribute('tabindex')) return;
      if (scrollOnly) {
        body.setAttribute('tabindex', '0');
        body.setAttribute('role', 'group');
        body.setAttribute('aria-labelledby', titleId);
      } else for (const name of ['tabindex', 'role', 'aria-labelledby']) body.removeAttribute(name);
    };
    check();
    // jsdom has no ResizeObserver; a browser always has one.
    const size = typeof ResizeObserver === 'undefined' ? undefined : new ResizeObserver(check);
    size?.observe(body);
    // `disabled` changes what the keyboard can reach. The check changes no observed attribute.
    const content = new MutationObserver(check);
    content.observe(body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['disabled'] });
    window.addEventListener('resize', check);
    return () => {
      size?.disconnect();
      content.disconnect();
      window.removeEventListener('resize', check);
    };
  }, [open, titleId]);

  const onKeyDown = (e: KeyboardEvent<HTMLDialogElement>) => {
    if (e.key !== 'Escape') return;
    e.preventDefault();
    onRequestClose('escape');
  };

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onKeyDown={onKeyDown}
      // Escape with the focus outside the dialog fires cancel only: block the native close, the caller decides.
      onCancel={(e) => {
        e.preventDefault();
        onRequestClose('escape');
      }}
      // A native close while `open` is still true (for example <form method="dialog">): tell the caller.
      onClose={() => {
        if (!openRef.current) return;
        openerRef.current?.focus();
        onRequestClose('button');
      }}
      className={cn(
        'm-auto max-w-[calc(100vw-2rem)] max-h-[calc(100dvh-2rem)] flex-col overflow-hidden rounded-xl open:flex border border-border-default bg-bg-surface p-0 text-text-primary shadow-lg',
        size === 'xl' ? 'w-[56rem]' : size === 'lg' ? 'w-[40rem]' : 'w-[32rem]',
      )}
    >
      <div className={cn('flex shrink-0 gap-3 p-5 pb-0', icon ? 'items-center' : 'items-start')}>
        {icon}
        <h2
          id={titleId}
          ref={headingRef}
          tabIndex={-1}
          onFocus={() => setQuietHeading(pointerInput)}
          className={cn('flex-1 text-heading-3', quietHeading && 'outline-none')}
        >
          {title}
        </h2>
        <button
          type="button"
          aria-label={strings.dialogClose}
          onClick={() => onRequestClose('button')}
          className={cn(
            'flex size-8 shrink-0 items-center justify-center rounded-md text-text-secondary hover:bg-bg-subtle hover:text-text-primary',
            !icon && '-mt-1',
          )}
        >
          <svg viewBox="0 0 24 24" aria-hidden="true" className="size-4 fill-none stroke-current stroke-2">
            <path d="M6 6l12 12M18 6 6 18" />
          </svg>
        </button>
      </div>
      <div ref={bodyRef} className="min-h-0 overflow-y-auto p-5 text-body">
        {children}
      </div>
      {footer && (
        <div className="flex shrink-0 justify-end gap-2 border-t border-border-subtle bg-bg-subtle px-5 py-3">{footer}</div>
      )}
    </dialog>
  );
}
