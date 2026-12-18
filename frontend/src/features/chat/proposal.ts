import { apiFetch } from '@/api/client';
import type { WidgetSpec } from '@/generated/widget-spec';
import { chatStrings as s } from './strings';

// The API WidgetProposal (docs/api/openapi.yaml, REQ-042): one change set for one dashboard, or for
// a new dashboard. The stream event and the history are untrusted: asProposal checks the fields.
export type ProposalStatus = 'pending' | 'approved' | 'rejected' | 'ended';

// `sql`: the SELECT of a widget on an AI query; null for a widget on a metric or a dataset.
export type ProposalStep =
  | { op: 'add'; spec: unknown; sql: string | null }
  | { op: 'change'; widgetId: string; spec: unknown; sql: string | null }
  | { op: 'remove' | 'move'; widgetId: string };

export interface Proposal {
  id: string;
  sessionId: string;
  status: ProposalStatus;
  // The server takes an approval only with this hash; null when the proposal is not pending.
  hash: string | null;
  dashboardId: string | null;
  dashboardTitle: string;
  isNewDashboard: boolean;
  steps: ProposalStep[];
  // The specs that the steps change, remove or move, by widget ID.
  current: Record<string, unknown>;
}

const STATUSES: ProposalStatus[] = ['pending', 'approved', 'rejected', 'ended'];

function asStep(value: unknown): ProposalStep | null {
  if (typeof value !== 'object' || value === null) return null;
  const v = value as Record<string, unknown>;
  const spec = typeof v.spec === 'object' && v.spec !== null ? v.spec : null;
  const widgetId = typeof v.widget_id === 'string' ? v.widget_id : null;
  const sql = typeof v.sql === 'string' ? v.sql : null;
  if (v.op === 'add') return spec && { op: 'add', spec, sql };
  if (v.op === 'change') return spec && widgetId ? { op: 'change', widgetId, spec, sql } : null;
  if (v.op === 'remove' || v.op === 'move') return widgetId ? { op: v.op, widgetId } : null;
  return null;
}

export function asProposal(value: unknown): Proposal | null {
  if (typeof value !== 'object' || value === null) return null;
  const v = value as Record<string, unknown>;
  const status = STATUSES.find((known) => known === v.status);
  const steps = Array.isArray(v.steps) ? v.steps.map(asStep) : [];
  if (typeof v.id !== 'string' || !status || steps.length === 0 || steps.includes(null)) return null;
  return {
    id: v.id,
    sessionId: typeof v.sessionId === 'string' ? v.sessionId : '',
    status,
    hash: typeof v.hash === 'string' ? v.hash : null,
    dashboardId: typeof v.dashboardId === 'string' ? v.dashboardId : null,
    dashboardTitle: typeof v.dashboardTitle === 'string' ? v.dashboardTitle : '',
    isNewDashboard: v.isNewDashboard === true,
    steps: steps as ProposalStep[],
    current: typeof v.current === 'object' && v.current !== null ? (v.current as Record<string, unknown>) : {},
  };
}

export type StepMark = 'new' | 'changed' | 'removed' | 'moved';

const MARKS: Record<ProposalStep['op'], StepMark> = {
  add: 'new',
  change: 'changed',
  remove: 'removed',
  move: 'moved',
};

const TYPES: WidgetSpec['type'][] = ['kpi', 'line', 'bar', 'table', 'area', 'donut'];

// True for the spec of a widget on a query of the AI (`query.ai_query`), not on an approved metric.
export function isAiQuery(spec: unknown): boolean {
  const query = (spec as { query?: unknown } | null | undefined)?.query;
  return typeof query === 'object' && query !== null && (query as { ai_query?: unknown }).ai_query === true;
}

// What one step shows in a list: the title and the form of its widget. A remove or move step
// names a widget of the dashboard, so its title comes from `current`.
export function stepView(step: ProposalStep, current: Record<string, unknown>) {
  const spec = (step.op === 'add' || step.op === 'change' ? step.spec : current[step.widgetId]) as
    | Record<string, unknown>
    | undefined;
  return {
    mark: MARKS[step.op],
    title: typeof spec?.title === 'string' ? spec.title : '',
    type: TYPES.find((t) => t === spec?.type) ?? null,
    aiQuery: isAiQuery(spec),
  };
}

export function countMarks(steps: ProposalStep[]): Record<StepMark, number> {
  const counts: Record<StepMark, number> = { new: 0, changed: 0, removed: 0, moved: 0 };
  for (const step of steps) counts[MARKS[step.op]] += 1;
  return counts;
}

// Apply or discard. The answer of an approval is the dashboard after the change (REQ-043).
export function decideProposal(proposal: Pick<Proposal, 'id' | 'hash'>, approve: boolean): Promise<Response> {
  return apiFetch(`/api/approvals/${encodeURIComponent(proposal.id)}/${approve ? 'approve' : 'reject'}`, {
    method: 'POST',
    ...(approve && {
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ hash: proposal.hash }),
    }),
  });
}

// "2 added · 1 changed": only the kinds of step that the change set has.
export function countText(steps: ProposalStep[]): string {
  const counts = countMarks(steps);
  return (Object.keys(counts) as StepMark[])
    .filter((mark) => counts[mark] > 0)
    .map((mark) => s.counts[mark](counts[mark]))
    .join(' · ');
}
