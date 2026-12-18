import { useQueryClient } from '@tanstack/react-query';
import { Link } from '@tanstack/react-router';
import { LayoutDashboard } from 'lucide-react';
import { useEffect, useId, useRef, useState, type FormEvent } from 'react';
import { createPortal } from 'react-dom';
import { apiFetch } from '@/api/client';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { AiQueryWidget } from '@/features/dashboards/AiQueryWidget';
import { useDashboards } from '@/features/dashboards/api';
import { Dialog, dialogFooter } from '@/features/dashboards/Dialog';
import type { WidgetSpec } from '@/generated/widget-spec';
import { asSpec, ChatWidget } from './ChatWidget';
import { isAiQuery } from './proposal';
import { chatStrings as s } from './strings';

// A chart that the AI shows under an answer (the API AnswerChart, REQ-035). The page names it by
// session and chart ID: the server holds the spec and the SQL that it uses.
interface Chart {
  id: string;
  sessionId: string;
  spec: WidgetSpec;
  // The SELECT of a chart on an AI query, to show it. The page never sends it back.
  sql: string | null;
}

interface Added {
  id: string;
  title: string;
}

// The stream event and the history are untrusted: a bad chart shows a message, not a crash.
function asChart(value: unknown): Chart | null {
  if (typeof value !== 'object' || value === null) return null;
  const v = value as Record<string, unknown>;
  const spec = asSpec(v.spec);
  if (!spec || typeof v.id !== 'string' || typeof v.sessionId !== 'string') return null;
  return { id: v.id, sessionId: v.sessionId, spec, sql: typeof v.sql === 'string' ? v.sql : null };
}

const NEW = 'new';
const field = 'mt-1 block h-9 w-full rounded-md border bg-bg-surface px-3 text-body shadow-xs';

// The user picks an own dashboard or a new one. The click is the approval, so there is no proposal.
function AddDialog({ chart, onClose, onAdded }: { chart: Chart; onClose: () => void; onAdded: (to: Added) => void }) {
  const list = useDashboards();
  const client = useQueryClient();
  const id = useId();
  const own = (list.data ?? []).filter((d) => d.editable);
  const [target, setTarget] = useState<string | null>(null);
  const [title, setTitle] = useState(chart.spec.title);
  const [missing, setMissing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  // The first own dashboard is the default. Without one, the chart starts a new dashboard.
  const chosen = target ?? own[0]?.id ?? NEW;

  async function add(body: { title: string } | { dashboardId: string }): Promise<Added | string> {
    const path = `/api/chat/sessions/${encodeURIComponent(chart.sessionId)}/charts/${encodeURIComponent(chart.id)}/add`;
    try {
      const response = await apiFetch(path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      const answer = (await response.json().catch(() => null)) as Record<string, unknown> | null;
      if (response.ok && typeof answer?.dashboardId === 'string')
        return { id: answer.dashboardId, title: typeof answer.title === 'string' ? answer.title : '' };
      // A 422 says in plain words why: the query is no longer allowed, or the dashboard is full.
      if (response.status === 422 && typeof answer?.detail === 'string') return answer.detail;
      return response.status === 404 ? s.addGone : s.addFailed;
    } catch {
      return s.addFailed;
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const trimmed = title.trim();
    if (chosen === NEW && !trimmed) return setMissing(true);
    setBusy(true);
    setFailure(null);
    const result = await add(chosen === NEW ? { title: trimmed } : { dashboardId: chosen });
    if (typeof result === 'string') {
      setFailure(result);
      setBusy(false);
      return;
    }
    await client.invalidateQueries({ queryKey: ['dashboards'] });
    onAdded(result);
  }

  return (
    <Dialog title={s.addTitle(chart.spec.title)} onClose={onClose}>
      <form onSubmit={(event) => void submit(event)} noValidate className="space-y-4">
        <p className="text-body text-text-secondary">{isAiQuery(chart.spec) ? s.addAiQueryText : s.addText}</p>
        {list.isPending ? (
          <p role="status" className="text-body text-text-secondary">
            {s.addLoading}
          </p>
        ) : (
          <div>
            <label htmlFor={`${id}-target`} className="text-label text-text-primary">
              {s.addTarget}
            </label>
            <select
              id={`${id}-target`}
              value={chosen}
              onChange={(e) => setTarget(e.target.value)}
              className={`${field} border-border-control hover:border-border-strong`}
            >
              {own.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.title}
                </option>
              ))}
              <option value={NEW}>{s.addNew}</option>
            </select>
          </div>
        )}
        {!list.isPending && chosen === NEW && (
          <div>
            <label htmlFor={`${id}-title`} className="text-label text-text-primary">
              {s.addNewTitle}
            </label>
            <input
              id={`${id}-title`}
              required
              maxLength={200}
              value={title}
              aria-invalid={missing ? true : undefined}
              aria-describedby={missing ? `${id}-title-error` : undefined}
              onChange={(e) => {
                setTitle(e.target.value);
                setMissing(false);
              }}
              className={`${field} ${missing ? 'border-error' : 'border-border-control hover:border-border-strong'}`}
            />
            {missing && (
              <p id={`${id}-title-error`} role="alert" className="mt-1 text-caption text-error-fg">
                {s.addTitleRequired}
              </p>
            )}
          </div>
        )}
        {failure && <Alert status="error" title={failure} />}
        <div className={dialogFooter}>
          <Button type="button" variant="secondary" onClick={onClose}>
            {s.addCancel}
          </Button>
          <Button type="submit" disabled={busy || list.isPending}>
            {s.addConfirm}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

function Shown({ chart }: { chart: Chart }) {
  const [open, setOpen] = useState(false);
  const [added, setAdded] = useState<Added | null>(null);
  const openLink = useRef<HTMLAnchorElement>(null);
  // One add for each chart here: a second click would add the same widget again. The button
  // is then off and cannot take the focus back from the dialog, so the link takes it.
  useEffect(() => {
    if (added) openLink.current?.focus();
  }, [added]);

  return (
    // No frame of its own: the widget brings its card, and the button stays close to it.
    <>
      <section aria-label={s.chartLabel(chart.spec.title)} className="mt-4">
        {isAiQuery(chart.spec) ? (
          <AiQueryWidget
            spec={chart.spec}
            source={{ chartId: chart.id, sessionId: chart.sessionId }}
            sql={chart.sql}
          />
        ) : (
          <ChatWidget spec={chart.spec} />
        )}
        <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-2">
          <Button type="button" variant="secondary" size="sm" disabled={added !== null} onClick={() => setOpen(true)}>
            <LayoutDashboard aria-hidden="true" className="size-4" strokeWidth={1.75} />
            {s.addToDashboard}
          </Button>
          {added && (
            <p role="status" className="flex flex-wrap items-center gap-x-2 text-body text-text-secondary">
              {s.added(added.title)}
              <Link
                ref={openLink}
                to="/dashboards/$id"
                params={{ id: added.id }}
                className="inline-flex min-h-6 items-center rounded-xs text-label text-text-link hover:underline"
              >
                {s.openDashboard}
              </Link>
            </p>
          )}
        </div>
      </section>
      {open &&
        // On the body: an ancestor with a transform would hold the fixed dialog inside the message.
        createPortal(
          <AddDialog
            chart={chart}
            onClose={() => setOpen(false)}
            onAdded={(to) => {
              setAdded(to);
              setOpen(false);
            }}
          />,
          document.body,
        )}
    </>
  );
}

export function AnswerChart({ chart }: { chart: unknown }) {
  const valid = asChart(chart);
  return valid ? (
    <Shown chart={valid} />
  ) : (
    <p role="alert" className="mt-2">
      {s.widgetInvalid}
    </p>
  );
}
