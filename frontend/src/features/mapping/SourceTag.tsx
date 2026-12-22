import { Badge } from '@/components/ui/badge';
import { Meter } from '@/components/ui/meter';
import asana from '@/assets/sources/asana.svg';
import hubspot from '@/assets/sources/hubspot.svg';
import jira from '@/assets/sources/jira.svg';
import moco from '@/assets/sources/moco.svg';
import notion from '@/assets/sources/notion.svg';

// The connector `teamos` reads a Notion workspace: it shows the Notion mark. A link names that source `notion`, a connector `teamos`.
const LOGO: Record<string, string> = { moco, teamos: notion, notion, jira, asana, hubspot };

// The source of a record as a tag: the product mark is decoration, the name carries the meaning.
export function SourceTag({ source, name }: { source: string; name: string }) {
  const logo = LOGO[source];
  return (
    <Badge kind="tag" className="shrink-0 bg-bg-surface text-text-primary">
      {logo && <img src={logo} alt="" className="size-3.5" />}
      {name}
    </Badge>
  );
}

// How sure a suggestion is: the bar is decoration, the percent carries the meaning.
export function Confidence({ value, text }: { value: number; text: string }) {
  return (
    <span className="inline-flex items-center gap-2 font-mono tabular-nums">
      <Meter value={value} tone={value >= 0.8 ? 'success' : value >= 0.6 ? 'brand' : 'warning'} className="w-14" />
      {text}
    </span>
  );
}
