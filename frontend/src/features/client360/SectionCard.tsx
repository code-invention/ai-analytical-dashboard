import { useId, type ReactNode } from "react";
import { Card, CardHeader } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import type { Section } from "./api";
import { client360Strings as cs } from "./strings";

// A section without a confirmed link is exactly {status: 'no_linked_record'} (REQ-030).
export function SectionCard<T>({
  title,
  source,
  section,
  className,
  children,
}: {
  title: string;
  source: string;
  section: Section<T>;
  className?: string;
  children: (ok: Extract<Section<T>, { status: "ok" }>) => ReactNode;
}) {
  const id = useId();
  return (
    <section aria-labelledby={id} className={className}>
      <Card className="h-full">
        <CardHeader title={<span id={id}>{title}</span>} headingLevel={2} />
        {section.status === "no_linked_record" ? (
          <EmptyState
            compact
            title={cs.noLinkedRecord}
            description={cs.noLinkedRecordFor(source)}
          />
        ) : (
          children(section as Extract<Section<T>, { status: "ok" }>)
        )}
      </Card>
    </section>
  );
}
