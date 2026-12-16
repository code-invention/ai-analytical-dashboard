import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { cn } from '@/lib/utils';
import { strings } from '@/strings';

type ToastKind = 'success' | 'error';
interface ToastItem {
  id: number;
  kind: ToastKind;
  message: string;
}

interface ToastApi {
  success: (message: string) => void;
  error: (message: string) => void;
}

const ToastContext = createContext<ToastApi | null>(null);

export const SUCCESS_TOAST_MS = 8000;

export function useToast(): ToastApi {
  const api = useContext(ToastContext);
  if (!api) throw new Error('useToast needs a ToastProvider');
  return api;
}

// Mounted once, in the app shell. Not for use inside a modal dialog: the region is not in the top layer, so the dialog covers it. Show errors inline there.
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const nextId = useRef(1);
  const regionRef = useRef<HTMLDivElement>(null);

  const add = useCallback((kind: ToastKind, message: string) => {
    setToasts((all) => [...all, { id: nextId.current++, kind, message }]);
  }, []);
  const remove = useCallback((id: number) => setToasts((all) => all.filter((t) => t.id !== id)), []);
  const api = useMemo<ToastApi>(
    () => ({
      success: (m) => add('success', m),
      error: (m) => add('error', m),
    }),
    [add],
  );

  // The region is fixed at the bottom: scroll padding keeps a focused element above it (WCAG 2.4.11).
  useEffect(() => {
    const root = document.documentElement;
    root.style.scrollPaddingBottom = toasts.length ? `${(regionRef.current?.offsetHeight ?? 0) + 16}px` : '';
    return () => {
      root.style.scrollPaddingBottom = '';
    };
  }, [toasts]);

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div ref={regionRef} className="fixed bottom-4 right-4 z-50 flex w-[24rem] flex-col gap-2">
        {/* The live regions stay mounted all the time (WCAG 4.1.3). A toast has no role of its own, so it is announced once and a page alert stays unique. */}
        <div role="group" aria-live="polite" aria-label={strings.toastRegionStatus} className="flex flex-col gap-2">
          {toasts
            .filter((t) => t.kind === 'success')
            .map((t) => (
              <Toast key={t.id} toast={t} onClose={remove} />
            ))}
        </div>
        <div role="group" aria-live="assertive" aria-label={strings.toastRegionAlert} className="flex flex-col gap-2">
          {toasts
            .filter((t) => t.kind === 'error')
            .map((t) => (
              <Toast key={t.id} toast={t} onClose={remove} />
            ))}
        </div>
      </div>
    </ToastContext.Provider>
  );
}

function Toast({ toast, onClose }: { toast: ToastItem; onClose: (id: number) => void }) {
  const { id, kind, message } = toast;
  const remaining = useRef(SUCCESS_TOAST_MS);
  const startedAt = useRef(0);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const hovered = useRef(false);
  const focused = useRef(false);

  const start = useCallback(() => {
    if (kind !== 'success') return;
    startedAt.current = Date.now();
    timer.current = setTimeout(() => onClose(id), remaining.current);
  }, [kind, id, onClose]);
  const pause = useCallback(() => {
    if (timer.current === undefined) return;
    clearTimeout(timer.current);
    timer.current = undefined;
    remaining.current -= Date.now() - startedAt.current;
  }, []);

  useEffect(() => {
    start();
    return pause;
  }, [start, pause]);

  const set = (flag: typeof hovered, value: boolean) => {
    flag.current = value;
    if (hovered.current || focused.current) pause();
    else if (timer.current === undefined) start();
  };

  return (
    <div
      onMouseEnter={() => set(hovered, true)}
      onMouseLeave={() => set(hovered, false)}
      onFocus={() => set(focused, true)}
      onBlur={() => set(focused, false)}
      className="flex animate-rise items-center gap-3 rounded-lg bg-bg-inverse px-3.5 py-3 text-body text-text-inverse shadow-lg"
    >
      <span
        aria-hidden="true"
        className={cn(
          'flex size-5 shrink-0 items-center justify-center rounded-full text-text-on-brand',
          kind === 'error' ? 'bg-error' : 'bg-success',
        )}
      >
        <svg viewBox="0 0 24 24" className="size-3 fill-none stroke-current stroke-2">
          <path d={kind === 'error' ? 'M6 6l12 12M18 6 6 18' : 'm5 12 5 5 9-10'} />
        </svg>
      </span>
      <span className="min-w-0 flex-1">{message}</span>
      <button
        type="button"
        aria-label={strings.toastClose}
        onClick={() => onClose(id)}
        className="flex size-6 shrink-0 items-center justify-center rounded-sm hover:bg-bg-subtle hover:text-text-primary"
      >
        <svg viewBox="0 0 24 24" aria-hidden="true" className="size-3.5 fill-none stroke-current stroke-2">
          <path d="M6 6l12 12M18 6 6 18" />
        </svg>
      </button>
    </div>
  );
}
