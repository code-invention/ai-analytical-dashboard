import hubspot from '@/assets/sources/hubspot.svg';
import jira from '@/assets/sources/jira.svg';
import moco from '@/assets/sources/moco.svg';
import notion from '@/assets/sources/notion.svg';
import type { SourceId } from './api';

// TeamOS is a Notion workspace: it shows the Notion mark.
const LOGO: Record<SourceId, string> = { moco, teamos: notion, jira, hubspot };

// The tile is decoration: the name of the source is always next to it.
export function SourceLogo({ source }: { source: SourceId }) {
  return (
    <span aria-hidden="true" className="flex size-10 shrink-0 items-center justify-center rounded-lg border border-border-default bg-bg-surface">
      <img src={LOGO[source]} alt="" className="size-6" />
    </span>
  );
}
