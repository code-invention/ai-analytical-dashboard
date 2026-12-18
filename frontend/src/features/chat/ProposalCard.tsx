import { useQueryClient } from '@tanstack/react-query';
import { Link } from '@tanstack/react-router';
import { WandSparkles } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Alert } from '@/components/ui/alert';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardHeader } from '@/components/ui/card';
import { IconTile } from '@/components/ui/icon-tile';
import { AiQueryWidget, type AiQuerySource } from '@/features/dashboards/AiQueryWidget';
import { aiQueryStrings } from '@/features/dashboards/strings';
import { dashboardStrings } from '@/strings';
import { WidgetTypeIcon } from '@/widgets/WidgetTypeIcon';
import { asSpec, ChatWidget } from './ChatWidget';
import { countText, decideProposal, isAiQuery, stepView, type Proposal, type StepMark } from './proposal';
import { chatStrings as s } from './strings';

// What the user did on this card: `retry` after a server error, `final` after an answer that a
// retry cannot change.
type Phase = 'idle' | 'busy' | 'retry' | 'final' | 'approved' | 'rejected';

export const MARK_STATUS: Record<StepMark, 'success' | 'info' | 'error' | 'neutral'> = {
  new: 'success',
  changed: 'info',
  removed: 'error',
  moved: 'neutral',
};

function Steps({ proposal }: { proposal: Proposal }) {
  return (
    <>
      <ul
        aria-label={s.proposalSteps}
        className="divide-y divide-border-subtle rounded-md border border-border-default bg-bg-surface"
      >
        {proposal.steps.map((step, i) => {
          const { mark, title, type, aiQuery } = stepView(step, proposal.current);
          return (
            <li key={i} className="flex items-center gap-3 px-3 py-2">
              {type && <WidgetTypeIcon type={type} className="size-4 shrink-0 text-text-muted" />}
              <span className="min-w-0 flex-1 truncate text-body text-text-primary">{title || s.unnamedWidget}</span>
              {type && <span className="shrink-0 text-caption text-text-muted">{dashboardStrings.types[type]}</span>}
              {aiQuery && (
                <Badge kind="tag" status="warning" className="shrink-0" title={aiQueryStrings.mark}>
                  {aiQueryStrings.short}
                </Badge>
              )}
              <Badge kind="tag" status={MARK_STATUS[mark]} className="shrink-0">
                {s.marks[mark]}
              </Badge>
            </li>
          );
        })}
      </ul>
      <p className="mt-2 text-caption text-text-secondary">{countText(proposal.steps)}</p>
    </>
  );
}

// One widget of a proposal with one step. A widget on an AI query reads its rows by reference
// (`source`): the browser has the SQL only to show it, the server runs its own copy.
function StepWidget({ spec, source, sql }: { spec: unknown; source: AiQuerySource; sql?: string | null }) {
  const valid = asSpec(spec);
  return valid && isAiQuery(valid) ? (
    <AiQueryWidget spec={valid} source={source} sql={sql} />
  ) : (
    <ChatWidget spec={spec} />
  );
}

// Nothing is written until the user applies (REQ-043). One card per proposal.
// `superseded`: a later message of the user ended a proposal that nobody decided.
export function ProposalCard({ proposal, superseded = false }: { proposal: Proposal; superseded?: boolean }) {
  const [phase, setPhase] = useState<Phase>('idle');
  const [appliedTo, setAppliedTo] = useState(proposal.dashboardId);
  const client = useQueryClient();
  const result = useRef<HTMLDivElement>(null);
  const acted = phase === 'approved' || phase === 'rejected' || phase === 'final';
  const status = acted ? phase : proposal.status === 'pending' && superseded ? 'ended' : proposal.status;
  // A change set with one step shows its widget live and takes the decision on the card.
  const only = proposal.steps.length === 1 ? proposal.steps[0]! : null;
  const pending = status === 'pending';
  // The server gives the rows of a proposed AI query only while the proposal is pending: after
  // that the card lists the step.
  const live = only && (only.op === 'add' || only.op === 'change') && (pending || !isAiQuery(only.spec)) ? only : null;
  const current = live?.op === 'change' ? proposal.current[live.widgetId] : undefined;
  const before = pending || !isAiQuery(current) ? current : undefined;

  // The buttons disappear after a decision: move focus to the result (WCAG 2.4.3).
  useEffect(() => {
    if (acted) result.current?.focus();
  }, [acted]);

  async function decide(approve: boolean) {
    setPhase('busy');
    try {
      const response = await decideProposal(proposal, approve);
      if (!response.ok) {
        // 403, 404 and 409 do not change on a retry; a 5xx may.
        setPhase(response.status >= 500 ? 'retry' : 'final');
        return;
      }
      if (approve) {
        // The answer is the dashboard after the change; a new dashboard gets its ID here.
        const dashboard = (await response.json().catch(() => null)) as { id?: unknown } | null;
        if (typeof dashboard?.id === 'string') setAppliedTo(dashboard.id);
        await client.invalidateQueries({ queryKey: ['dashboards'] });
      }
      setPhase(approve ? 'approved' : 'rejected');
    } catch {
      setPhase('retry');
    }
  }

  const preview = (
    <Link to="/dashboards/preview/$proposalId" params={{ proposalId: proposal.id }} search={{ sessionId: proposal.sessionId }}>
      {s.openPreview}
    </Link>
  );

  return (
    <Card compact className="border-info-border bg-bg-brand-subtle">
      <section aria-label={s.proposalLabel}>
        <CardHeader
          media={
            <IconTile tone="solid" size="md">
              <WandSparkles strokeWidth={1.75} />
            </IconTile>
          }
          title={
            proposal.isNewDashboard
              ? s.proposalNewDashboard(proposal.dashboardTitle)
              : s.proposalChanges(proposal.dashboardTitle)
          }
          meta={status === 'pending' && <span className="text-text-secondary">{s.proposalHint}</span>}
          headingLevel={4}
        />
        {live ? (
          <div className={before ? 'grid gap-4 md:grid-cols-2' : ''}>
            {before !== undefined && (
              <section aria-label={s.proposalCurrent}>
                <p className="mb-2 font-mono text-overline uppercase text-text-secondary">{s.proposalCurrent}</p>
                {live.op === 'change' && <StepWidget spec={before} source={{ widgetId: live.widgetId }} />}
              </section>
            )}
            <section aria-label={s.proposalProposed}>
              <p className="mb-2 font-mono text-overline uppercase text-text-secondary">{s.proposalProposed}</p>
              <StepWidget
                spec={live.spec}
                source={{ proposalId: proposal.id, sessionId: proposal.sessionId || undefined, step: 0 }}
                sql={live.sql}
              />
            </section>
          </div>
        ) : (
          <Steps proposal={proposal} />
        )}
        <div ref={result} tabIndex={-1} className="mt-4 outline-none">
          {status === 'approved' && (
            <Alert
              status="success"
              title={s.proposalApplied}
              action={
                appliedTo && (
                  <Button asChild variant="secondary" size="sm">
                    <Link to="/dashboards/$id" params={{ id: appliedTo }}>
                      {s.openDashboard}
                    </Link>
                  </Button>
                )
              }
            />
          )}
          {status === 'rejected' && <Alert status="info" title={s.proposalDiscarded} />}
          {status === 'ended' && <Alert status="info" title={s.proposalEnded} />}
          {status === 'final' && <Alert status="error" title={s.proposalFinal} />}
          {phase === 'retry' && <Alert status="error" title={s.proposalFailed} />}
        </div>
        {status === 'pending' && (
          <div className="mt-4 flex flex-wrap gap-2">
            {only ? (
              <Button onClick={() => void decide(true)} disabled={phase === 'busy'}>
                {s.apply}
              </Button>
            ) : (
              <Button asChild>{preview}</Button>
            )}
            <Button variant="secondary" onClick={() => void decide(false)} disabled={phase === 'busy'}>
              {s.discard}
            </Button>
            {only && (
              <Button asChild variant="ghost">
                {preview}
              </Button>
            )}
          </div>
        )}
      </section>
    </Card>
  );
}
