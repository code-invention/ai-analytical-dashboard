import type { ReactNode } from 'react';
import type { WidgetSpec } from '@/generated/widget-spec';
import { WidgetRenderer } from '@/widgets/WidgetRenderer';
import type { QueryResult } from '@/widgets/types';
import { ApiError, useClient360, type Client360, type Section } from './api';
import { client360Strings as cs } from './strings';
import { strings } from '@/strings';

const spec = (type: 'kpi' | 'table', title: string): WidgetSpec => ({
  spec_version: 1,
  type,
  title,
  query: {},
});

const table = (columns: string[], rows: QueryResult['rows']): QueryResult => ({
  columns,
  rows,
});
const pct = (v: number | null) => (v === null ? null : `${Math.round(v * 100)}%`);

// Only http(s) URLs become links; any other scheme (javascript:, data:) shows the plain title.
function safeHref(url: string | null): string | null {
  if (!url) return null;
  try {
    const { protocol } = new URL(url);
    return protocol === 'http:' || protocol === 'https:' ? url : null;
  } catch {
    return null;
  }
}

const box = 'rounded-lg border border-border-default p-5';

// A section without a confirmed link is exactly {status: 'no_linked_record'} (REQ-030).
function SectionBox<T>({
  title,
  source,
  section,
  children,
}: {
  title: string;
  source: string;
  section: Section<T>;
  children: (ok: Extract<Section<T>, { status: 'ok' }>) => ReactNode;
}) {
  if (section.status === 'no_linked_record') {
    return (
      <section aria-label={title} className={box}>
        <h2 className="mb-2 text-lg font-semibold">{title}</h2>
        <p className="text-text-muted">
          <strong>{cs.noLinkedRecord}</strong>. {cs.noLinkedRecordFor(source)}
        </p>
      </section>
    );
  }
  return <>{children(section as Extract<Section<T>, { status: 'ok' }>)}</>;
}

function Links({ links }: { links: Client360['links'] }) {
  return (
    <section aria-labelledby="client360-links" className={box}>
      <h2 id="client360-links" className="mb-2 text-lg font-semibold">
        {cs.linksTitle}
      </h2>
      {links.length === 0 ? (
        <p>{cs.noLinks}</p>
      ) : (
        <ul className="list-disc pl-5">
          {links.map((l, i) => (
            <li key={`${l.source}:${l.sourceId}:${i}`}>
              {cs.sources[l.source] ?? l.source}: {l.name ?? l.sourceId}{' '}
              <span className="font-mono text-caption text-text-muted">{l.sourceId}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function Client360View({ clientId }: { clientId: string }) {
  const q = useClient360(clientId);
  if (q.isPending) return <p role="status">{strings.loading}</p>;
  if (q.isError)
    return (
      <p role="alert">
        {q.error instanceof ApiError && (q.error.status === 404 || q.error.status === 422)
          ? cs.notFound
          : cs.loadFailed}
      </p>
    );
  const c = q.data;
  return (
    <>
      <h1 className="mb-6 text-heading-1">{c.name}</h1>
      <div className="grid grid-cols-2 gap-6">
        <div className="col-span-2">
          <Links links={c.links} />
        </div>
        <SectionBox title={cs.hoursTitle} source={cs.sources.moco} section={c.hours}>
          {(h) => (
            <div className="space-y-4">
              <WidgetRenderer
                spec={spec('kpi', cs.hoursTotal)}
                data={table(['value'], [[h.total]])}
              />
              <WidgetRenderer
                spec={spec('table', cs.hoursTitle)}
                data={table(
                  ['Person', 'Hours'],
                  h.persons.map((p) => [p.name, p.hours]),
                )}
              />
            </div>
          )}
        </SectionBox>
        <SectionBox title={cs.dealsTitle} source={cs.sources.hubspot} section={c.deals}>
          {(d) => (
            <WidgetRenderer
              spec={spec('table', cs.dealsTitle)}
              data={table(
                ['Deal', 'Stage', 'Amount', 'Close date'],
                d.deals.map((x) => [
                  x.name,
                  x.stage,
                  x.amount === null ? null : `${x.amount} ${x.currency}`,
                  x.closeDate,
                ]),
              )}
            />
          )}
        </SectionBox>
        <SectionBox title={cs.deliveryTitle} source={cs.sources.jira} section={c.delivery}>
          {(d) => (
            <WidgetRenderer
              spec={spec('table', cs.deliveryTitle)}
              data={table(
                [
                  'Project',
                  'Open issues',
                  'Overdue',
                  'Overdue share',
                  'Sprint completion',
                  'Open bugs',
                ],
                d.projects.map((p) => [
                  p.name,
                  p.openIssues,
                  p.overdueIssues,
                  pct(p.overdueShare),
                  pct(p.sprintCompletion),
                  p.openBugs,
                ]),
              )}
            />
          )}
        </SectionBox>
        <SectionBox title={cs.teamosTitle} source={cs.sources.teamos} section={c.teamos}>
          {(t) => (
            <section aria-label={cs.teamosTitle} className={box}>
              <h2 className="mb-2 text-lg font-semibold">{cs.teamosTitle}</h2>
              <ul className="list-disc pl-5">
                {t.pages.map((p, i) => (
                  <li key={`${p.title}:${i}`}>
                    {safeHref(p.url) ? (
                      <a
                        className="text-text-link underline"
                        href={safeHref(p.url) ?? undefined}
                        aria-label={cs.openLink(p.title)}
                      >
                        {p.title}
                      </a>
                    ) : (
                      p.title
                    )}
                    {p.lastEditedAt && (
                      <span className="text-caption text-text-muted">
                        {' '}
                        (edited {p.lastEditedAt.slice(0, 10)})
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          )}
        </SectionBox>
      </div>
    </>
  );
}
