import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { apiFetch } from '@/api/client';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { Card, CardHeader } from '@/components/ui/card';
import { ChatWidget } from './ChatWidget';
import { chatStrings as s } from './strings';

// The `proposal` stream event (REQ-042). The event is untrusted: asProposal checks the fields.
export interface Proposal {
  id: string;
  spec: unknown;
  specHash: string;
  dashboardId: string;
  currentSpec: unknown;
}

type Phase = 'idle' | 'busy' | 'approved' | 'rejected' | 'failed';

export function asProposal(value: unknown): Proposal | null {
  if (typeof value !== 'object' || value === null) return null;
  const v = value as Record<string, unknown>;
  if (
    typeof v.id !== 'string' ||
    typeof v.spec_hash !== 'string' ||
    typeof v.spec !== 'object' ||
    !v.spec
  )
    return null;
  return {
    id: v.id,
    spec: v.spec,
    specHash: v.spec_hash,
    dashboardId: typeof v.dashboard_id === 'string' ? v.dashboard_id : '',
    currentSpec: v.current_spec ?? null,
  };
}

// One card per agent turn (ADR-006). Nothing is written until the user approves (REQ-043).
export function ProposalCard({ proposal }: { proposal: Proposal }) {
  const [phase, setPhase] = useState<Phase>('idle');
  const client = useQueryClient();
  const change = proposal.currentSpec !== null;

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
              ...(proposal.dashboardId && {
                dashboardId: proposal.dashboardId,
              }),
            }),
          }),
        },
      );
      if (!response.ok) throw new Error(String(response.status));
      setPhase(approve ? 'approved' : 'rejected');
      if (approve) await client.invalidateQueries({ queryKey: ['dashboards'] });
    } catch {
      setPhase('failed');
    }
  }

  return (
    <Card compact aria-label={s.proposalLabel}>
      <CardHeader
        title={change ? s.proposalChange : s.proposalNew}
        meta={s.proposalHint}
        headingLevel={4}
      />
      <div className={change ? 'grid gap-4 md:grid-cols-2' : ''}>
        {change && (
          <section aria-label={s.proposalCurrent}>
            <p className='mb-2 text-label text-text-secondary'>
              {s.proposalCurrent}
            </p>
            <ChatWidget spec={proposal.currentSpec} />
          </section>
        )}
        <section aria-label={s.proposalProposed}>
          <p className='mb-2 text-label text-text-secondary'>
            {s.proposalProposed}
          </p>
          <ChatWidget spec={proposal.spec} />
        </section>
      </div>
      {phase === 'approved' && (
        <Alert status='success' title={s.proposalApproved} className='mt-4' />
      )}
      {phase === 'rejected' && (
        <Alert status='info' title={s.proposalRejected} className='mt-4' />
      )}
      {phase === 'failed' && (
        <Alert status='error' title={s.proposalFailed} className='mt-4' />
      )}
      {(phase === 'idle' || phase === 'busy' || phase === 'failed') && (
        <div className='mt-4 flex gap-2'>
          <Button onClick={() => void decide(true)} disabled={phase === 'busy'}>
            {s.approve}
          </Button>
          <Button
            variant='secondary'
            onClick={() => void decide(false)}
            disabled={phase === 'busy'}
          >
            {s.reject}
          </Button>
        </div>
      )}
    </Card>
  );
}
