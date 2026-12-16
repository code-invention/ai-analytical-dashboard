import { useQueryClient } from '@tanstack/react-query';
import { WandSparkles } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { apiFetch } from '@/api/client';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Card, CardHeader } from '@/components/ui/card';
import { IconTile } from '@/components/ui/icon-tile';
import { ChatWidget } from './ChatWidget';
import { chatStrings as s } from './strings';

// The `proposal` stream event: the API WidgetProposal (docs/api/openapi.yaml, REQ-042).
// The event is untrusted: asProposal checks the fields.
export interface Proposal {
  id: string;
  proposed: unknown;
  specHash: string;
  dashboardId: string;
  current: unknown;
}

type Phase = 'idle' | 'busy' | 'approved' | 'rejected' | 'retry' | 'final';

export function asProposal(value: unknown): Proposal | null {
  if (typeof value !== 'object' || value === null) return null;
  const v = value as Record<string, unknown>;
  if (
    typeof v.id !== 'string' ||
    typeof v.specHash !== 'string' ||
    typeof v.proposed !== 'object' ||
    !v.proposed
  )
    return null;
  return {
    id: v.id,
    proposed: v.proposed,
    specHash: v.specHash,
    dashboardId: typeof v.dashboardId === 'string' ? v.dashboardId : '',
    current: v.current ?? null,
  };
}

// Nothing is written until the user approves (REQ-043). One card per proposal event.
export function ProposalCard({ proposal }: { proposal: Proposal }) {
  const [phase, setPhase] = useState<Phase>('idle');
  const client = useQueryClient();
  const result = useRef<HTMLDivElement>(null);
  const change = proposal.current !== null;
  const decided = phase === 'approved' || phase === 'rejected' || phase === 'final';

  // The buttons disappear after a decision: move focus to the result (WCAG 2.4.3).
  useEffect(() => {
    if (decided) result.current?.focus();
  }, [decided]);

  async function decide(approve: boolean) {
    setPhase('busy');
    try {
      const response = await apiFetch(
        `/api/approvals/${proposal.id}/${approve ? 'approve' : 'reject'}`,
        {
          method: 'POST',
          ...(approve && {
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              specHash: proposal.specHash,
              ...(proposal.dashboardId && { dashboardId: proposal.dashboardId }),
            }),
          }),
        },
      );
      if (!response.ok) {
        // 403, 404 and 409 do not change on a retry; a 5xx may.
        setPhase(response.status >= 500 ? 'retry' : 'final');
        return;
      }
      setPhase(approve ? 'approved' : 'rejected');
      if (approve) await client.invalidateQueries({ queryKey: ['dashboards'] });
    } catch {
      setPhase('retry');
    }
  }

  return (
    <Card compact className="border-info-border bg-bg-brand-subtle">
      <section aria-label={s.proposalLabel}>
        <CardHeader
          media={
            <IconTile tone="solid" size="md">
              <WandSparkles strokeWidth={1.75} />
            </IconTile>
          }
          title={change ? s.proposalChange : s.proposalNew}
          meta={<span className="text-text-secondary">{s.proposalHint}</span>}
          headingLevel={4}
        />
        <div className={change ? 'grid gap-4 md:grid-cols-2' : ''}>
          {change && (
            <section aria-label={s.proposalCurrent}>
              <p className="mb-2 font-mono text-overline uppercase text-text-secondary">{s.proposalCurrent}</p>
              <ChatWidget spec={proposal.current} />
            </section>
          )}
          <section aria-label={s.proposalProposed}>
            <p className="mb-2 font-mono text-overline uppercase text-text-secondary">{s.proposalProposed}</p>
            <ChatWidget spec={proposal.proposed} />
          </section>
        </div>
        <div ref={result} tabIndex={-1} className="mt-4 outline-none">
          {phase === 'approved' && <Alert status="success" title={s.proposalApproved} />}
          {phase === 'rejected' && <Alert status="info" title={s.proposalRejected} />}
          {phase === 'final' && <Alert status="error" title={s.proposalFinal} />}
          {phase === 'retry' && <Alert status="error" title={s.proposalFailed} />}
        </div>
        {!decided && (
          <div className="mt-4 flex gap-2">
            <Button onClick={() => void decide(true)} disabled={phase === 'busy'}>
              {s.approve}
            </Button>
            <Button
              variant="secondary"
              onClick={() => void decide(false)}
              disabled={phase === 'busy'}
            >
              {s.reject}
            </Button>
          </div>
        )}
      </section>
    </Card>
  );
}
