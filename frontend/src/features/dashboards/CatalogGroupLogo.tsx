import { Layers } from 'lucide-react';
import { SourceLogo } from '@/features/data-sources/SourceLogo';
import { logoSource, type CatalogGroup } from './catalog';

// The mark before the name of a group of ready widgets: the logo of the app, or one mark for
// the widgets that join apps. It is decoration: the name of the group is next to it.
export function CatalogGroupLogo({ group }: { group: CatalogGroup }) {
  if (group !== 'joined') return <SourceLogo source={logoSource(group)} size="sm" />;
  return (
    <span
      aria-hidden="true"
      className="flex size-6 shrink-0 items-center justify-center rounded-sm border border-border-default bg-bg-surface shadow-xs"
    >
      <Layers className="size-3.5 text-text-secondary" />
    </span>
  );
}
