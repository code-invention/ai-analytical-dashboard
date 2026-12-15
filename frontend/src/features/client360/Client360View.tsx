import { PageHeader } from '@/components/shell/PageHeader';
import { Badge } from '@/components/ui/badge';
import { ErrorState } from '@/components/ui/error-state';
import { StatCard } from '@/components/ui/stat-card';
import { useFreshness } from '@/api/freshness';
import type { WidgetSpec } from '@/generated/widget-spec';
import { WidgetRenderer } from '@/widgets/WidgetRenderer';
import { strings } from '@/strings';
import { ApiError, useClient360, type Client360, type SourceName } from './api';
import { DataTable } from './DataTable';
import { SourceRecords } from './SourceRecords';
import { SectionCard } from './SectionCard';
import { client360Strings as cs } from './strings';
import { AtRiskBadge } from '@/features/risk/AtRiskBadge';
import { useActiveTenantId, useAtRisk, type AtRiskProject } from '@/features/risk/api';
import { ProjectsSection, TeamosSummary } from './ProjectsSection';

const pct = (v: number | null) => (v === null ? null : `${Math.round(v * 100)}%`);
const num = new Intl.NumberFormat('en');

function dealTotals(deals: { amount: number | null; currency: string }[]): string {
  const sums = new Map<string, number>();
  for (const d of deals) if (d.amount !== null) sums.set(d.currency, (sums.get(d.currency) ?? 0) + d.amount);
  return sums.size === 0 ? cs.noDealAmount : [...sums].map(([cur, v]) => `${num.format(v)} ${cur}`).join(', ');
}

// REQ-032: the word follows the flags of GET /api/projects/at-risk, so it never disagrees with the badges (the server applies the thresholds).
// No projects, or the flags did not load: no word.
function health(delivery: Client360['delivery'], flagged: AtRiskProject[] | undefined) {
  if (delivery.status !== 'ok' || delivery.projects.length === 0) return null;
  const overdue = delivery.projects.reduce((n, p) => n + p.overdueIssues, 0);
  if (!flagged) return { overdue, value: undefined, tone: undefined };
  const ids = new Set(flagged.map((p) => p.projectId));
  const atRisk = delivery.projects.some((p) => ids.has(p.projectId));
  return {
    value: atRisk ? cs.atRisk : cs.healthy,
    tone: atRisk ? ('warning' as const) : ('success' as const),
    overdue,
  };
}

// The badge names the rules of each flagged project of this client (REQ-032).
function FlaggedProjects({ ids, flagged, failed }: { ids: string[]; flagged: AtRiskProject[] | undefined; failed: boolean }) {
  if (failed) return <p role="alert" className="mt-4 text-body text-error-fg">{cs.flaggedFailed}</p>;
  const mine = flagged?.filter((p) => ids.includes(p.projectId)) ?? [];
  if (mine.length === 0) return null;
  return (
    <ul aria-label={cs.flaggedLabel} className="mt-4 grid gap-3">
      {mine.map((p) => (
        <li key={p.projectId}>
          <p className="mb-1 text-label text-text-primary">{p.projectName}</p>
          <AtRiskBadge project={p} />
        </li>
      ))}
    </ul>
  );
}

function SourceBadge({ source, linked, records }: { source: SourceName; linked: boolean; records: string[] }) {
  const name = cs.sources[source];
  return (
    <Badge kind="tag" status={linked ? 'success' : 'neutral'}>
      <span aria-hidden="true" className={`size-1.5 rounded-full ${linked ? 'bg-success' : 'bg-text-muted'}`} />
      {linked ? cs.badgeLinked(name, records) : cs.badgeUnlinked(name)}
    </Badge>
  );
}

function Stats({ c, jira, hubspot, links, flagged }: { c: Client360; jira: boolean; hubspot: boolean; links: number; flagged: AtRiskProject[] | undefined }) {
  const hours = c.hours.status === 'ok' ? c.hours : null;
  const deals = c.deals.status === 'ok' ? c.deals.deals : null;
  const h = jira ? health(c.delivery, flagged) : null;
  const withData = [c.hours, c.teamos, ...(hubspot ? [c.deals] : []), ...(jira ? [c.delivery] : [])].filter(
    (s) => s.status === 'ok',
  ).length;
  const cols = ['grid-cols-2', 'grid-cols-3', 'grid-cols-4'][(jira ? 1 : 0) + (hubspot ? 1 : 0)];
  return (
    <div className={`mb-6 grid gap-6 ${cols}`}>
      <StatCard
        label={cs.hoursStat}
        value={hours ? cs.hoursValue(num.format(hours.total)) : cs.placeholder}
        sub={hours ? cs.hoursStatSub : cs.noLinkedRecord}
      />
      {hubspot && (
        <StatCard
          label={cs.dealsStat}
          value={deals ? String(deals.length) : cs.placeholder}
          sub={deals ? dealTotals(deals) : cs.noLinkedRecord}
        />
      )}
      {jira && (
        <StatCard
          label={cs.deliveryStat}
          value={h ? String(h.overdue) : cs.placeholder}
          delta={h?.value}
          tone={h?.tone}
          sub={h ? cs.deliveryOverdue : c.delivery.status === 'ok' ? cs.noProjects : cs.noLinkedRecord}
        />
      )}
      <StatCard label={cs.linkedStat} value={String(links)} sub={cs.linkedStatSub(withData)} />
    </div>
  );
}

const chartSpec: WidgetSpec = {
  spec_version: 1,
  type: 'bar',
  title: cs.hoursChart,
  query: {},
};

export function Client360View({ clientId }: { clientId: string }) {
  const q = useClient360(clientId);
  const freshness = useFreshness();
  const flagged = useAtRisk(useActiveTenantId());
  // Wait for the freshness check too, so the Jira parts do not appear after the first paint; an error means hidden.
  if (q.isPending || freshness.isPending || (q.isError && q.isFetching)) return <p role="status">{strings.loading}</p>;
  if (q.isError) {
    const missing = q.error instanceof ApiError && (q.error.status === 404 || q.error.status === 422);
    return missing ? (
      <p role="alert">{cs.notFound}</p>
    ) : (
      <ErrorState title={cs.loadFailed} onRetry={() => void q.refetch()} />
    );
  }
  const c = q.data;
  // Jira and HubSpot show only when the tenant has the connector enabled; they stay hidden while the check fails.
  const enabled = (source: SourceName) => freshness.data?.some((s) => s.source === source) === true;
  const jira = enabled('jira');
  const hubspot = enabled('hubspot');
  // The flags matter only for a client with Jira projects; any other client does not wait for them.
  if (jira && c.delivery.status === 'ok' && c.delivery.projects.length > 0 && flagged.isPending) {
    return <p role="status">{strings.loading}</p>;
  }
  const links = c.links.filter((l) => (l.source !== 'jira' || jira) && (l.source !== 'hubspot' || hubspot));
  const recordsOf = (s: SourceName) => links.filter((x) => x.source === s).map((x) => x.name ?? x.sourceId);
  const sources: [SourceName, boolean][] = [
    ['moco', c.hours.status === 'ok'],
    ...(jira ? ([['jira', c.delivery.status === 'ok']] as [SourceName, boolean][]) : []),
    ['teamos', c.teamos.status === 'ok'],
    ...(hubspot ? ([['hubspot', c.deals.status === 'ok']] as [SourceName, boolean][]) : []),
  ];
  return (
    <>
      <PageHeader title={c.name} meta={cs.pageMeta(sources.filter(([, ok]) => ok).length, sources.length)} />
      <ul aria-label={cs.sourcesLabel} className="-mt-3 mb-6 flex flex-wrap gap-2">
        {sources.map(([s, ok]) => (
          <li key={s}>
            <SourceBadge source={s} linked={ok} records={recordsOf(s)} />
          </li>
        ))}
      </ul>
      {links.length === 0 && <p className="-mt-3 mb-6 text-body text-text-muted">{cs.noLinks}</p>}
      <Stats c={c} jira={jira} hubspot={hubspot} links={links.length} flagged={flagged.data} />
      <div className="mb-6 grid grid-cols-3 gap-6">
        <SectionCard className="col-span-2" title={cs.hoursTitle} source={cs.sources.moco} section={c.hours}>
          {(h) => (
            <WidgetRenderer
              spec={chartSpec}
              hideTitle
              data={{
                columns: cs.hoursColumns,
                rows: h.persons.map((p) => [p.name, p.hours]),
              }}
            />
          )}
        </SectionCard>
        <SectionCard title={cs.teamosTitle} source={cs.sources.teamos} section={c.teamos}>
          {(t) =>
            t.projects.length === 0 ? (
              <p className="text-body text-text-muted">{cs.teamosEmpty}</p>
            ) : (
              <TeamosSummary projects={t.projects} />
            )
          }
        </SectionCard>
      </div>
      {c.teamos.status === 'ok' && c.teamos.projects.length > 0 && <ProjectsSection projects={c.teamos.projects} />}
      {hubspot && (
        <SectionCard className="mb-6" title={cs.dealsTitle} source={cs.sources.hubspot} section={c.deals}>
          {(d) => (
            <DataTable
              caption={cs.dealsTitle}
              columns={cs.dealsColumns}
              numeric={[false, false, true, true]}
              rows={d.deals.map((x) => [
                x.name,
                x.stage,
                x.amount === null ? null : `${num.format(x.amount)} ${x.currency}`,
                x.closeDate,
              ])}
            />
          )}
        </SectionCard>
      )}
      {jira && (
        <SectionCard title={cs.deliveryTitle} source={cs.sources.jira} section={c.delivery}>
          {(d) => (
            <>
              <DataTable
                caption={cs.deliveryTitle}
                columns={cs.deliveryColumns}
                numeric={[false, true, true, true, true, true]}
                rows={d.projects.map((p) => [
                  p.name,
                  p.openIssues,
                  p.overdueIssues,
                  pct(p.overdueShare),
                  pct(p.sprintCompletion),
                  p.openBugs,
                ])}
              />
              <FlaggedProjects ids={d.projects.map((p) => p.projectId)} flagged={flagged.data} failed={flagged.isError} />
            </>
          )}
        </SectionCard>
      )}
      {links.length > 0 && <SourceRecords links={links} />}
    </>
  );
}
