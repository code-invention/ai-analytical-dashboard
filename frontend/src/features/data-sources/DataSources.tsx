import { Link, useNavigate, useSearch } from '@tanstack/react-router';
import { PageHeader } from '@/components/shell/PageHeader';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonCard } from '@/components/ui/skeleton';
import { useEffect, useRef, useState } from 'react';
import { isReviewSource, useClientReview, useConnectors, useRetryImport, type Connector, type SourceId } from './api';
import { ConnectDialog, type Returned } from './ConnectDialog';
import { ManagePanel } from './ManagePanel';
import { SourceCard } from './SourceCard';
import { StandardDashboardsNotice } from './StandardDashboardsNotice';
import { OpenItemsNotice } from '@/features/onboarding/OpenItemsNotice';
import { UploadSection } from '@/features/uploads/UploadSection';
import { openConfigKeys, useChecklist } from '@/features/onboarding/api';
import { dataSourcesStrings as s } from './strings';
import { firstOpenStep, type StartStep } from './sync';

const ORDER: SourceId[] = ['moco', 'teamos', 'jira', 'hubspot'];

function ConnectedCard({
  connector,
  tenantId,
  onConnect,
  onContinue,
  onManage,
}: {
  connector: Connector;
  tenantId: string;
  // Undefined while a setup item is open: the card shows no Connect button.
  onConnect?: (source: SourceId) => void;
  onContinue: (connector: Connector) => void;
  onManage: (source: SourceId) => void;
}) {
  const { source } = connector;
  // Review only after a finished import (REQ-093).
  const reviewable =
    isReviewSource(source) &&
    connector.status !== 'not_connected' &&
    (connector.firstImport.state === 'succeeded' || connector.lastSuccessAt != null);
  const review = useClientReview(tenantId, isReviewSource(source) ? source : 'teamos', reviewable);
  const retry = useRetryImport(tenantId);
  return (
    <SourceCard
      connector={connector}
      onConnect={onConnect}
      onContinue={onContinue}
      onManage={onManage}
      reviewCount={reviewable ? review.data?.length : undefined}
      onRetry={() => retry.mutate(source)}
      retryPending={retry.isPending}
      retryFailed={retry.isError}
    />
  );
}

// The Admin part of the page: the connector cards with their dialogs.
function Connectors({ tenantId }: { tenantId: string }) {
  const connectors = useConnectors(tenantId);
  const checklist = useChecklist(tenantId);
  // A checklist that cannot load does not block: the API answers 409 on a blocked connection anyway (REQ-085).
  const openItems = checklist.data ? openConfigKeys(checklist.data) : [];
  // Withhold Connect while a setup item is open (REQ-088), and while the status is not live: the API answers 409 then,
  // also when every item is done and "Finish setup" on the checklist is left (runbook step 4).
  const notReady = !!checklist.data && (checklist.data.status !== 'live' || openItems.length > 0);
  const blocked = checklist.isPending || notReady;
  const [connecting, setConnecting] = useState<SourceId | null>(null);
  const [managing, setManaging] = useState<SourceId | null>(null);
  const [startAt, setStartAt] = useState<StartStep>();
  const [returned, setReturned] = useState<Returned>();
  const restore = useRef<SourceId | null>(null);
  const search = useSearch({ strict: false }) as { connect?: string; step?: number; oauth?: string };
  const navigate = useNavigate();
  const cards = ORDER.flatMap((source) => connectors.data?.find((c) => c.source === source) ?? []);

  const importDone = cards.some((c) => c.firstImport.state === 'succeeded' || c.lastSuccessAt != null);
  const managed = cards.find((c) => c.source === managing);

  // After a pass the card turns "Connected" and its button goes away, so the opener is gone.
  // The focus then goes to the card heading, which stays.
  useEffect(() => {
    if (!restore.current || connecting) return;
    document.getElementById(`source-${restore.current}-heading`)?.focus();
    restore.current = null;
  }, [connecting]);

  // The return from Notion opens the dialog once the cards are there; then the values leave the URL,
  // so a reload shows nothing again (REQ-096).
  const [handled, setHandled] = useState(false);
  // Wait for fresh cards: a cached list may not show the access that the callback stored.
  const fromNotion = connectors.isSuccess && !connectors.isFetching && search.connect === 'teamos';
  if (fromNotion && !handled) {
    // A crafted link with step=2 shows success only when the server says the access is stored from Notion.
    const teamos = cards.find((c) => c.source === 'teamos');
    const confirmed = teamos?.accessKind === 'oauth' && teamos.status !== 'not_connected';
    setHandled(true);
    setReturned(search.oauth === 'stopped' ? 'stopped' : search.oauth === 'failed' ? 'failed' : search.step === 2 && confirmed ? 'connected' : undefined);
    setStartAt(undefined);
    setConnecting('teamos');
  }
  useEffect(() => {
    if (!fromNotion || !handled) return;
    void navigate({ to: '/admin/data-sources', search: {}, replace: true });
  }, [fromNotion, handled, navigate]);

  return (
    <>
      {notReady && <OpenItemsNotice keys={openItems} />}
      <StandardDashboardsNotice tenantId={tenantId} importDone={importDone} />
      {connectors.isPending && (
        <div role="status" className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {ORDER.map((source) => (
            <SkeletonCard key={source} lines={3} />
          ))}
        </div>
      )}
      {connectors.isError && (
        <ErrorState
          title={s.loadFailedTitle}
          description={s.loadFailedBody}
          retryLabel={s.retry}
          onRetry={() => void connectors.refetch()}
        />
      )}
      {connectors.isSuccess && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {cards.map((connector) => (
            <ConnectedCard
              key={connector.source}
              connector={connector}
              tenantId={tenantId}
              onConnect={
                blocked
                  ? undefined
                  : (source) => {
                      setStartAt(undefined);
                      setConnecting(source);
                    }
              }
              onManage={setManaging}
              onContinue={(c) => {
                setStartAt(firstOpenStep(c));
                setConnecting(c.source);
              }}
            />
          ))}
        </div>
      )}
      {managing && managed && (
        <ManagePanel
          connector={managed}
          tenantId={tenantId}
          onClose={() => setManaging(null)}
          onReplace={() => {
            setManaging(null);
            setStartAt(undefined);
            setConnecting(managing);
          }}
          onChangeSync={() => {
            setManaging(null);
            setStartAt('sync');
            setConnecting(managing);
          }}
        />
      )}
      {connecting && (
        <ConnectDialog
          source={connecting}
          tenantId={tenantId}
          startAt={startAt}
          returned={returned}
          oauthAvailable={connecting === 'teamos' && cards.find((c) => c.source === 'teamos')?.oauthAvailable === true}
          onClose={(passed) => {
            if (passed) restore.current = connecting;
            setReturned(undefined);
            setConnecting(null);
          }}
        />
      )}
    </>
  );
}

// Each part shows to the role that can use it: the connectors to an Admin, the uploads to a Management user.
export function DataSources({ tenantId, admin = true, uploads = false }: { tenantId: string; admin?: boolean; uploads?: boolean }) {
  return (
    <>
      <PageHeader
        title={s.title}
        meta={s.meta(admin, uploads)}
        actions={
          admin && (
            <div className="flex gap-2">
              <Button asChild variant="secondary">
                <Link to="/admin/mapping/clients">{s.mapClients}</Link>
              </Button>
              <Button asChild variant="secondary">
                <Link to="/admin/mapping/projects">{s.mapProjects}</Link>
              </Button>
              <Button asChild variant="secondary">
                <Link to="/admin/mapping/people">{s.mapPeople}</Link>
              </Button>
            </div>
          )
        }
      />
      {admin && <Connectors tenantId={tenantId} />}
      {uploads && <UploadSection className={admin ? 'mt-4' : undefined} />}
    </>
  );
}
