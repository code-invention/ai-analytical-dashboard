import type { ReactNode } from 'react';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import { ErrorState } from '@/components/ui/error-state';
import { useFreshness } from '@/api/freshness';
import { strings } from '@/strings';
import { ApiError, useClient360, type Client360, type SourceName } from './api';
import { DataTable } from './DataTable';
import { SectionCard } from './SectionCard';
import { client360Strings as cs } from './strings';
import { AtRiskBadge } from '@/features/risk/AtRiskBadge';
import { useActiveTenantId, useAtRisk, type AtRiskProject } from '@/features/risk/api';
import { day, ProjectsSection, statusCounts, type Project } from './ProjectsSection';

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

// The first letters of the first two words: "Acme Test GmbH" gives "AT".
const initials = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0]!.toUpperCase())
    .join('');

interface Fact {
  label: string;
  value: ReactNode;
  sub?: string;
}

function projectFacts(teamos: Client360['teamos']): Fact[] {
  if (teamos.status !== 'ok') return [{ label: cs.projectsTitle, value: cs.placeholder, sub: cs.noLinkedRecord }];
  const projects: Project[] = teamos.projects;
  const facts: Fact[] = [
    {
      label: cs.projectsTitle,
      value: String(projects.length),
      sub:
        projects.length === 0
          ? cs.noProjects
          : statusCounts(projects)
              .map(([status, n]) => `${n} ${status}`)
              .join(' · '),
    },
  ];
  const people = new Set(projects.flatMap((p) => (p.team ?? []).flatMap((r) => (r.name?.trim() ? [r.name.trim()] : []))));
  if (people.size > 0) facts.push({ label: cs.peopleFact, value: String(people.size), sub: cs.peopleFactSub });
  const latest = projects
    .filter((p) => p.lastEditedAt)
    .sort((a, b) => b.lastEditedAt!.localeCompare(a.lastEditedAt!))[0];
  if (latest) facts.push({ label: cs.lastUpdateFact, value: day(latest.lastEditedAt!), sub: latest.name });
  return facts;
}

// The client and its key figures in one card; a fact shows only for a source that the tenant uses.
function ClientHeader({ c, jira, hubspot, asana, sources, recordsOf, flagged }: {
  c: Client360;
  jira: boolean;
  hubspot: boolean;
  asana: boolean;
  sources: [SourceName, boolean][];
  recordsOf: (source: SourceName) => string[];
  flagged: AtRiskProject[] | undefined;
}) {
  const deals = c.deals.status === 'ok' ? c.deals.deals : null;
  const h = jira ? health(c.delivery, flagged) : null;
  // Never the sum of the project rows: a task of two linked projects is in both rows.
  const tasks = c.tasks?.status === 'ok' ? c.tasks.totals : null;
  const facts: Fact[] = [
    ...projectFacts(c.teamos),
    ...(hubspot
      ? [{ label: cs.dealsStat, value: deals ? String(deals.length) : cs.placeholder, sub: deals ? dealTotals(deals) : cs.noLinkedRecord }]
      : []),
    ...(jira
      ? [
          {
            label: cs.deliveryStat,
            value: (
              <span className="flex items-center gap-2">
                {h ? String(h.overdue) : cs.placeholder}
                {h?.value && <Badge status={h.tone}>{h.value}</Badge>}
              </span>
            ),
            sub: h ? cs.deliveryOverdue : c.delivery.status === 'ok' ? cs.noProjects : cs.noLinkedRecord,
          },
        ]
      : []),
    ...(asana
      ? [
          {
            label: cs.tasksStat,
            value: tasks ? String(tasks.openTasks) : cs.placeholder,
            sub: tasks ? cs.tasksOverdue(tasks.overdueTasks) : cs.noLinkedRecord,
          },
        ]
      : []),
  ];
  return (
    <Card className="mb-6 flex flex-wrap items-center justify-between gap-x-10 gap-y-6">
      <div className="flex min-w-0 items-center gap-4">
        <span
          aria-hidden="true"
          className="flex size-12 shrink-0 items-center justify-center rounded-lg bg-action-strong text-heading-3 text-text-inverse"
        >
          {initials(c.name)}
        </span>
        <div className="min-w-0">
          <h1 className="text-heading-1 text-text-primary">{c.name}</h1>
          <ul aria-label={cs.sourcesLabel} className="mt-2 flex flex-wrap gap-2">
            {sources.map(([s, ok]) => (
              <li key={s}>
                <SourceBadge source={s} linked={ok} records={recordsOf(s)} />
              </li>
            ))}
          </ul>
        </div>
      </div>
      <div role="group" aria-label={cs.factsLabel}>
        <dl className="flex flex-wrap gap-y-4">
        {facts.map((fact) => (
          <div key={fact.label} className="flex flex-col gap-1 border-l border-border-default px-6 first:border-l-0 first:pl-0 last:pr-0">
            <dt className="font-mono text-overline uppercase text-text-muted">{fact.label}</dt>
            <dd className="text-heading-2 tabular-nums text-text-primary">{fact.value}</dd>
            {fact.sub && <dd className="max-w-48 truncate text-caption text-text-muted">{fact.sub}</dd>}
          </div>
        ))}
        </dl>
      </div>
    </Card>
  );
}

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
  // Jira, HubSpot and Asana show only when the tenant has the connector enabled; they stay hidden while the check fails.
  const enabled = (source: SourceName) => freshness.data?.some((s) => s.source === source) === true;
  const jira = enabled('jira');
  const hubspot = enabled('hubspot');
  const asana = enabled('asana');
  const tasks: Client360['tasks'] & object = c.tasks ?? { status: 'no_linked_record' };
  // The flags matter only for a client with Jira projects; any other client does not wait for them.
  if (jira && c.delivery.status === 'ok' && c.delivery.projects.length > 0 && flagged.isPending) {
    return <p role="status">{strings.loading}</p>;
  }
  // MOCO has no client records in AIAD (MOCO scope, 2026-11-30), so the page shows no MOCO part
  // (Tech Lead, 2026-12-15). The API still sends the hours section; the page does not read it.
  const links = c.links.filter(
    (l) =>
      l.source !== 'moco' &&
      (l.source !== 'jira' || jira) &&
      (l.source !== 'hubspot' || hubspot) &&
      (l.source !== 'asana' || asana),
  );
  const recordsOf = (s: SourceName) => links.filter((x) => x.source === s).map((x) => x.name ?? x.sourceId);
  const sources: [SourceName, boolean][] = [
    ['teamos', c.teamos.status === 'ok'],
    ...(jira ? ([['jira', c.delivery.status === 'ok']] as [SourceName, boolean][]) : []),
    ...(hubspot ? ([['hubspot', c.deals.status === 'ok']] as [SourceName, boolean][]) : []),
    ...(asana ? ([['asana', tasks.status === 'ok']] as [SourceName, boolean][]) : []),
  ];
  return (
    <>
      <ClientHeader c={c} jira={jira} hubspot={hubspot} asana={asana} sources={sources} recordsOf={recordsOf} flagged={flagged.data} />
      {links.length === 0 && <p className="-mt-3 mb-6 text-body text-text-muted">{cs.noLinks}</p>}
      {c.teamos.status === 'ok' && c.teamos.projects.length > 0 ? (
        <ProjectsSection projects={c.teamos.projects} />
      ) : (
        <SectionCard className="mb-6" title={cs.projectsTitle} source={cs.sources.teamos} section={c.teamos}>
          {() => <p className="text-body text-text-muted">{cs.teamosEmpty}</p>}
        </SectionCard>
      )}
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
        <SectionCard className={asana ? 'mb-6' : undefined} title={cs.deliveryTitle} source={cs.sources.jira} section={c.delivery}>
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
      {asana && (
        <SectionCard title={cs.tasksTitle} source={cs.sources.asana} section={tasks}>
          {(t) => (
            // Counts only: an Asana task has no name and no person in AIAD.
            <DataTable
              caption={cs.tasksTitle}
              columns={cs.tasksColumns}
              numeric={[false, true, true, true]}
              rows={t.projects.map((p) => [p.name, p.openTasks, p.overdueTasks, p.completedTasks])}
            />
          )}
        </SectionCard>
      )}
    </>
  );
}
