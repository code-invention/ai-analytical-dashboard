import { Link, useNavigate, useSearch } from '@tanstack/react-router';
import { Building2, CircleAlert, FolderKanban, Users, X } from 'lucide-react';
import { PageHeader } from '@/components/shell/PageHeader';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/error-state';
import { SkeletonCard } from '@/components/ui/skeleton';
import { cn } from '@/lib/utils';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { isReviewSource, useClientReview, useConnectors, useRetryImport, type Connector, type SourceId } from './api';
import { signInShown, siteMissing } from './connect';
import { ConnectDialog, type Returned } from './ConnectDialog';
import { ExcludedPagesDialog } from '@/features/excluded-pages/ExcludedPagesDialog';
import { useExcludedPages } from '@/features/excluded-pages/api';
import { ManagePanel } from './ManagePanel';
import { SourceCard } from './SourceCard';
import { StandardDashboardsNotice } from './StandardDashboardsNotice';
import { UploadCard } from '@/features/uploads/UploadCard';
import { dataSourcesStrings as s } from './strings';
import { firstOpenStep, type StartStep } from './sync';

const ORDER: SourceId[] = ['moco', 'teamos', 'jira', 'asana', 'hubspot'];

// One grid for every card, the upload card included: the rows take the height of the tallest card, so a card
// without access is as tall as a card with figures. Three columns from 1536 px: the content next to the sidebar
// is wide enough for three cards there; two columns below.
const GRID = 'grid grid-cols-1 gap-5 md:auto-rows-fr md:grid-cols-2 2xl:grid-cols-3';

function ConnectedCard({
  connector,
  tenantId,
  onConnect,
  onContinue,
  onManage,
  onExcluded,
  excludedCount,
}: {
  connector: Connector;
  tenantId: string;
  onConnect: (source: SourceId) => void;
  onContinue: (connector: Connector) => void;
  onManage: (source: SourceId) => void;
  onExcluded?: () => void;
  excludedCount?: number;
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
      onExcluded={onExcluded}
      excludedCount={excludedCount}
      reviewCount={reviewable ? review.data?.length : undefined}
      onRetry={() => retry.mutate(source)}
      retryPending={retry.isPending}
      retryFailed={retry.isError}
    />
  );
}

// The Admin part of the page: the connector cards with their dialogs. `extra` is the upload card, the last cell of the grid.
function Connectors({ tenantId, extra }: { tenantId: string; extra?: ReactNode }) {
  const connectors = useConnectors(tenantId);
  const [connecting, setConnecting] = useState<SourceId | null>(null);
  const [managing, setManaging] = useState<SourceId | null>(null);
  // The Notion pages that stay out of AIAD (REQ-057): the Notion card shows their count and opens the list.
  const [excluding, setExcluding] = useState(false);
  const excluded = useExcludedPages(tenantId);
  const [startAt, setStartAt] = useState<StartStep>();
  const [returned, setReturned] = useState<Returned>();
  // The provider did not confirm the end of an access: after a replacement by sign-in, and after "Remove access" (REQ-095).
  const [oldGrantLeft, setOldGrantLeft] = useState(false);
  const [removeWarning, setRemoveWarning] = useState<string>();
  const restore = useRef<SourceId | null>(null);
  const search = useSearch({ strict: false }) as { connect?: string; step?: number; oauth?: string; revoke?: string };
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

  // The return from a sign-in opens the dialog once the cards are there; then the values leave the URL,
  // so a reload shows nothing again (REQ-096, REQ-097).
  const [handled, setHandled] = useState(false);
  // Wait for fresh cards: a cached list may not show the access that the callback stored.
  // A link for a source that shows no sign-in opens nothing.
  const fresh = connectors.isSuccess && !connectors.isFetching;
  const back = fresh ? cards.find((c) => c.source === search.connect && signInShown(c.source, c.oauthAvailable)) : undefined;
  const fromSignIn = back !== undefined;
  if (back && !handled) {
    // A crafted link with step=2 shows success only when the server says the access is stored from a sign-in.
    const confirmed = back.accessKind === 'oauth' && back.status !== 'not_connected';
    setHandled(true);
    setReturned(search.oauth === 'stopped' ? 'stopped' : search.oauth === 'failed' ? 'failed' : search.step === 2 && confirmed ? 'connected' : undefined);
    setOldGrantLeft((search.revoke === 'failed' || search.revoke === 'none') && search.step === 2 && confirmed && !search.oauth);
    setStartAt(undefined);
    setConnecting(back.source);
  }
  useEffect(() => {
    if (!fromSignIn || !handled) return;
    void navigate({ to: '/admin/data-sources', search: {}, replace: true });
  }, [fromSignIn, handled, navigate]);

  return (
    <>
      <StandardDashboardsNotice tenantId={tenantId} importDone={importDone} />
      {removeWarning && (
        <Alert
          status="warning"
          className="mb-4"
          icon={<CircleAlert className="size-4" />}
          title={s.removeWarningTitle}
          action={
            <Button size="sm" variant="ghost" aria-label={s.closeMessage} onClick={() => setRemoveWarning(undefined)}>
              <X aria-hidden="true" className="size-4" />
            </Button>
          }
        >
          {removeWarning}
        </Alert>
      )}
      {connectors.isError && (
        <ErrorState
          title={s.loadFailedTitle}
          description={s.loadFailedBody}
          retryLabel={s.retry}
          onRetry={() => void connectors.refetch()}
        />
      )}
      {/* One grid element through every state of the list, with the upload card always its last child: a remount of
          that card would close an open upload dialog and drop its state (review of pull request 444). */}
      {(extra || !connectors.isError) && (
        <div className={cn(GRID, connectors.isError && 'mt-5')}>
          {connectors.isPending && (
            <div role="status" className="contents">
              {ORDER.map((source) => (
                <SkeletonCard key={source} lines={3} />
              ))}
            </div>
          )}
          {cards.map((connector) => (
            <ConnectedCard
              key={connector.source}
              connector={connector}
              tenantId={tenantId}
              onConnect={(source) => {
                setStartAt(undefined);
                setConnecting(source);
              }}
              onManage={setManaging}
              onExcluded={connector.source === 'teamos' ? () => setExcluding(true) : undefined}
              excludedCount={connector.source === 'teamos' ? excluded.data?.length : undefined}
              onContinue={(c) => {
                setStartAt(firstOpenStep(c));
                setConnecting(c.source);
              }}
            />
          ))}
          {extra}
        </div>
      )}
      {managing && managed && (
        <ManagePanel
          connector={managed}
          tenantId={tenantId}
          onClose={() => setManaging(null)}
          onRemoved={setRemoveWarning}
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
      {excluding && <ExcludedPagesDialog tenantId={tenantId} onClose={() => setExcluding(false)} />}
      {connecting && (
        <ConnectDialog
          source={connecting}
          tenantId={tenantId}
          startAt={startAt}
          returned={returned}
          oldGrantLeft={oldGrantLeft}
          oauthAvailable={cards.find((c) => c.source === connecting)?.oauthAvailable === true}
          // "Continue" and "Change" go on with the stored access: a Jira sign-in without a site asks for the site first.
          siteMissing={startAt !== undefined && siteMissing(cards.find((c) => c.source === connecting))}
          onClose={(passed) => {
            if (passed) restore.current = connecting;
            setReturned(undefined);
            setOldGrantLeft(false);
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
                <Link to="/admin/mapping/clients">
                  <Building2 aria-hidden="true" className="size-4 text-text-muted" strokeWidth={1.75} />
                  {s.mapClients}
                </Link>
              </Button>
              <Button asChild variant="secondary">
                <Link to="/admin/mapping/projects">
                  <FolderKanban aria-hidden="true" className="size-4 text-text-muted" strokeWidth={1.75} />
                  {s.mapProjects}
                </Link>
              </Button>
              <Button asChild variant="secondary">
                <Link to="/admin/mapping/people">
                  <Users aria-hidden="true" className="size-4 text-text-muted" strokeWidth={1.75} />
                  {s.mapPeople}
                </Link>
              </Button>
            </div>
          )
        }
      />
      {admin ? <Connectors tenantId={tenantId} extra={uploads && <UploadCard />} /> : uploads && <div className={GRID}><UploadCard /></div>}
    </>
  );
}
