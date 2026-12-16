import { Initials } from '@/components/ui/icon-tile';
import { Meter } from '@/components/ui/meter';
import { formatCell, isNamed, isRatio } from './format';
import type { Cell } from './types';

// The content of one table cell: a share shows as a percentage with a small bar, a name gets its initials.
// The bar is decoration: the percentage next to it is the value. A narrow table leaves the bar out, so its
// columns fit without a scroll bar (the table wrapper is the container).
export function CellContent({ column, cell }: { column: string | undefined; cell: Cell }) {
  if (typeof cell === 'number' && isRatio(column)) {
    return (
      <span className="inline-flex items-center justify-end gap-3">
        <Meter value={cell} size="sm" className="hidden w-16 @2xl:block" />
        <span className="w-14">{formatCell(column, cell)}</span>
      </span>
    );
  }
  return <>{formatCell(column, cell)}</>;
}

// The first cell of a row that names a person, a team, a project or a client.
export function NameMark({ column, cell }: { column: string | undefined; cell: Cell }) {
  if (!isNamed(column) || typeof cell !== 'string' || cell === '') return null;
  return <Initials name={cell} size="sm" shape="square" />;
}
