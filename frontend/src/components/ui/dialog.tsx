import { useCallback, useEffect, useId, useRef, type KeyboardEvent, type ReactNode, type Ref, type RefObject } from 'react';
import { strings } from '@/strings';

interface DialogProps {
  open: boolean;
  title: string;
  // Escape and the close button call this; the caller may ask for a confirmation before it sets `open` to false.
  // `reason` tells the Escape key from the close button: a caller may let Escape dismiss a confirmation and the button close.
  onRequestClose: (reason: 'escape' | 'button') => void;
  children: ReactNode;
  footer?: ReactNode;
  // Lets the caller move the focus to the heading, for example on a step change.
  headingRef?: Ref<HTMLHeadingElement>;
  // The control that gets the first focus. Default: the heading, not the close button the browser would pick.
  initialFocus?: RefObject<HTMLElement | null>;
}

// Native modal <dialog>: the browser traps the focus and makes the page behind it inert.
// A flow inside it shows errors inline, not with useToast: the toast region is not in the top layer.
export function Dialog({ open, title, onRequestClose, children, footer, headingRef, initialFocus }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const openerRef = useRef<HTMLElement | null>(null);
  const titleId = useId();
  const headingEl = useRef<HTMLHeadingElement | null>(null);
  const setHeading = useCallback(
    (el: HTMLHeadingElement | null) => {
      headingEl.current = el;
      if (typeof headingRef === 'function') headingRef(el);
      else if (headingRef) headingRef.current = el;
    },
    [headingRef],
  );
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
      (initialFocusRef.current?.current ?? headingEl.current)?.focus();
    } else if (!open && el.open) {
      el.close();
      openerRef.current?.focus();
      openerRef.current = null;
    }
  }, [open]);

  // The dialog closes with the page too: give the focus back to the opener.
  useEffect(
    () => () => {
      openerRef.current?.focus();
    },
    [],
  );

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
      className="m-auto w-[32rem] max-w-[calc(100vw-2rem)] max-h-[calc(100dvh-2rem)] flex-col rounded-xl open:flex border border-border-default bg-bg-surface p-0 text-text-primary shadow-lg"
    >
      <div className="flex shrink-0 items-start gap-3 p-5 pb-0">
        <h2
          id={titleId}
          ref={setHeading}
          tabIndex={-1}
          className="flex-1 text-heading-3"
        >
          {title}
        </h2>
        <button
          type="button"
          aria-label={strings.dialogClose}
          onClick={() => onRequestClose('button')}
          className="-mt-1 flex size-8 shrink-0 items-center justify-center rounded-md text-text-secondary hover:bg-bg-subtle hover:text-text-primary"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true" className="size-4 fill-none stroke-current stroke-2">
            <path d="M6 6l12 12M18 6 6 18" />
          </svg>
        </button>
      </div>
      <div className="min-h-0 overflow-y-auto p-5 text-body">{children}</div>
      {footer && <div className="flex shrink-0 justify-end gap-2 px-5 pb-5">{footer}</div>}
    </dialog>
  );
}
