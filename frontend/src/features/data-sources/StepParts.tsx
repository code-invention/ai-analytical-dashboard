import { useEffect, useRef, useState, type MutableRefObject, type ReactNode, type RefObject } from 'react';
import { createPortal } from 'react-dom';
import { useQueryClient } from '@tanstack/react-query';
import { CircleAlert } from 'lucide-react';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { connectorsKey, type SourceId } from './api';
import { saveSelection } from './sync';
import { syncStrings as t } from './sync-strings';

// The dialog reads this to decide what Escape, Close and the X button do.
export interface Guard {
  busy: boolean;
  // Set while a confirmation shows: Escape dismisses it instead of closing the dialog.
  escape?: () => void;
}

export interface StepProps {
  source: SourceId;
  tenantId: string;
  guardRef: MutableRefObject<Guard>;
  footerEl: HTMLElement | null;
  headingRef: RefObject<HTMLHeadingElement | null>;
  onClose: () => void;
  onNext: () => void;
}

// The footer buttons live in the dialog footer; the step renders them there.
export function Footer({ el, children }: { el: HTMLElement | null; children: ReactNode }) {
  return el ? createPortal(children, el) : null;
}

// After a confirmation closes, the focus goes to the first field, or to the step heading when there is none (REQ-076).
export function useRefocus(confirming: boolean, root: RefObject<HTMLElement | null>, heading: RefObject<HTMLElement | null>) {
  const was = useRef(false);
  useEffect(() => {
    if (was.current && !confirming) (root.current?.querySelector<HTMLElement>('input') ?? heading.current)?.focus();
    was.current = confirming;
  }, [confirming, root, heading]);
}

interface ConfirmProps {
  title: string;
  children?: ReactNode;
  confirmLabel: string;
  cancelLabel: string;
  onConfirm: () => void;
  onCancel: () => void;
  busy?: boolean;
  error?: string;
  // The safe choice has the focus first.
  focus: 'confirm' | 'cancel';
  // The confirm button is the danger button. AIAD-478 decides it for the other steps.
  destructive?: boolean;
}

export function ConfirmPanel({ title, children, confirmLabel, cancelLabel, onConfirm, onCancel, busy, error, focus, destructive }: ConfirmProps) {
  const target = useRef<HTMLButtonElement>(null);
  useEffect(() => target.current?.focus(), []);
  return (
    <div className="space-y-4">
      <Alert status="warning" title={title} icon={<CircleAlert className="size-4" />}>
        {children}
      </Alert>
      {error && (
        <p role="alert" className="text-body text-error-fg">
          {error}
        </p>
      )}
      <div className="flex justify-end gap-2">
        <Button key="cancel" variant="secondary" ref={focus === 'cancel' ? target : undefined} disabled={busy} onClick={onCancel}>
          {cancelLabel}
        </Button>
        <Button key="confirm" variant={destructive ? 'danger' : undefined} ref={focus === 'confirm' ? target : undefined} loading={busy} disabled={busy} onClick={onConfirm}>
          {confirmLabel}
        </Button>
      </div>
    </div>
  );
}

// The warning before a saved selection changes so that the reconciliation removes data (REQ-091). The Manage panel reuses it.
export function RemovalWarning(props: { message: string; busy?: boolean; error?: string; onConfirm: () => void; onCancel: () => void }) {
  const { message, ...rest } = props;
  return (
    <ConfirmPanel title={t.removalTitle} confirmLabel={t.removalConfirm} cancelLabel={t.keepEditing} focus="cancel" {...rest}>
      {message}
    </ConfirmPanel>
  );
}

// Saves the selection once at a time. The connectors query is invalidated before the mounted check.
export function useSave({ source, tenantId, onNext }: Pick<StepProps, 'source' | 'tenantId' | 'onNext'>) {
  const queryClient = useQueryClient();
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string>();
  const mounted = useMounted();
  const busy = useRef(false);
  const save = async (selection: Record<string, unknown>) => {
    if (busy.current) return;
    busy.current = true;
    setSaving(true);
    setError(undefined);
    const outcome = await saveSelection(source, selection);
    busy.current = false;
    if (outcome.ok) void queryClient.invalidateQueries({ queryKey: connectorsKey(tenantId) });
    if (!mounted.current) return;
    setSaving(false);
    if (outcome.ok) onNext();
    else setError(t.saveFailed(outcome.status));
  };
  return { saving, error, setError, save };
}

export function useMounted() {
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  return mounted;
}

// Tells the dialog when it must not close, and what Escape does instead.
export function useGuard(guardRef: MutableRefObject<Guard>, busy: boolean, escape?: () => void) {
  useEffect(() => {
    guardRef.current = { busy, escape };
  });
}
