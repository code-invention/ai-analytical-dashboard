import { Card, CardHeader } from "@/components/ui/card";
import type { Client360 } from "./api";
import { safeHref } from "./safe-href";
import { client360Strings as cs } from "./strings";

// Every visible link, so a client with several records per source shows all of them (REQ-030).
export function SourceRecords({ links }: { links: Client360["links"] }) {
  return (
    <section aria-labelledby="client360-records" className="mt-6">
      <Card>
        <CardHeader
          title={<span id="client360-records">{cs.recordsTitle}</span>}
          headingLevel={2}
        />
        <ul className="space-y-1 text-body">
          {links.map((l, i) => (
            <li key={`${l.source}:${l.sourceId}:${i}`}>
              {cs.sources[l.source]}:{" "}
              {safeHref(l.url ?? null) ? (
                <a
                  className="text-text-link underline"
                  href={safeHref(l.url ?? null) ?? undefined}
                  aria-label={cs.openRecord(
                    cs.sources[l.source],
                    l.name ?? l.sourceId,
                  )}
                >
                  {l.name ?? l.sourceId}
                </a>
              ) : (
                (l.name ?? l.sourceId)
              )}{" "}
              <span className="font-mono text-caption text-text-muted">
                {l.sourceId}
              </span>
            </li>
          ))}
        </ul>
      </Card>
    </section>
  );
}
