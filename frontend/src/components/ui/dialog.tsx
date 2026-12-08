import { useEffect, useId, useRef, type KeyboardEvent, type ReactNode, type Ref } from 'react';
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
}

// Native modal <dialog>: the browser traps the focus and makes the page behind it inert.
// A flow inside it shows errors inline, not with useToast: the toast region is not in the top layer.
export function Dialog({ open, title, onRequestClose, children, footer, headingRef }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const openerRef = useRef<HTMLElement | null>(null);
  const titleId = useId();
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
      className="m-auto w-[32rem] max-w-[calc(100vw-2rem)] rounded-xl border border-border-default bg-bg-surface p-0 text-text-primary shadow-lg"
    >
      <div className="flex items-start gap-3 p-5 pb-0">
        <h2
          id={titleId}
          ref={headingRef}
          tabIndex={-1}
          className="flex-1 text-heading-3 outline-none focus-visible:outline-2"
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
      <div className="p-5 text-body">{children}</div>
      {footer && <div className="flex justify-end gap-2 px-5 pb-5">{footer}</div>}
    </dialog>
  );
}
