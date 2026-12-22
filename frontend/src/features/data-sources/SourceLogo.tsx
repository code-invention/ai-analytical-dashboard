import asana from '@/assets/sources/asana.svg';
import hubspot from '@/assets/sources/hubspot.svg';
import jira from '@/assets/sources/jira.svg';
import moco from '@/assets/sources/moco.svg';
import notion from '@/assets/sources/notion.svg';
import type { SourceId } from './api';

// The connector `teamos` reads a Notion workspace: it shows the Notion mark.
const LOGO: Record<SourceId, string> = { moco, teamos: notion, jira, asana, hubspot };

const sizes = {
  sm: { tile: 'size-6 rounded-sm', mark: 'size-3.5' },
  md: { tile: 'size-10 rounded-lg', mark: 'size-6' },
  lg: { tile: 'size-12 rounded-lg', mark: 'size-7' },
};

export const hasSourceLogo = (source: string): source is SourceId => source in LOGO;

// The tile is decoration: the name of the source is always next to it.
export function SourceLogo({ source, size = 'md' }: { source: SourceId; size?: keyof typeof sizes }) {
  return (
    <span
      aria-hidden="true"
      className={`flex shrink-0 items-center justify-center border border-border-default bg-bg-surface shadow-xs ${sizes[size].tile}`}
    >
      <img src={LOGO[source]} alt="" className={sizes[size].mark} />
    </span>
  );
}
