import {
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  ChevronsDownUp,
  ChevronsLeftRight,
  ChevronsRightLeft,
  ChevronsUpDown,
  type LucideIcon,
} from 'lucide-react';
import type { ReactNode } from 'react';
import { Button } from '@/components/ui/button';
import { Card, CardHeader } from '@/components/ui/card';
import { gridStrings as s } from '@/strings';
import type { LayoutAction } from './layout';

const CONTROLS: { action: LayoutAction; label: string; icon: LucideIcon }[] = [
  { action: 'moveUp', label: s.moveUp, icon: ArrowUp },
  { action: 'moveDown', label: s.moveDown, icon: ArrowDown },
  { action: 'moveLeft', label: s.moveLeft, icon: ArrowLeft },
  { action: 'moveRight', label: s.moveRight, icon: ArrowRight },
  { action: 'wider', label: s.wider, icon: ChevronsLeftRight },
  { action: 'narrower', label: s.narrower, icon: ChevronsRightLeft },
  { action: 'taller', label: s.taller, icon: ChevronsUpDown },
  { action: 'shorter', label: s.shorter, icon: ChevronsDownUp },
];

interface Props {
  title: string;
  children: ReactNode;
  // Undefined when the layout controls are off (view-only, or Arrange not pressed).
  onAction?: (action: LayoutAction) => void;
}

export function WidgetFrame({ title, children, onAction }: Props) {
  return (
    <Card role="article" aria-label={title} className="flex h-full flex-col">
      <CardHeader title={title} headingLevel={2} className="mb-2" />
      {onAction && (
        <div role="group" aria-label={s.controlsLabel(title)} className="-mx-1 mb-2 flex flex-wrap gap-0.5">
          {CONTROLS.map(({ action, label, icon: Icon }) => (
            <Button
              key={action}
              type="button"
              variant="ghost"
              size="sm"
              aria-label={label}
              title={label}
              onClick={() => onAction(action)}
              className="px-1.5"
            >
              <Icon aria-hidden="true" className="size-4" strokeWidth={1.75} />
            </Button>
          ))}
        </div>
      )}
      <div className="min-h-0 flex-1 overflow-auto">{children}</div>
    </Card>
  );
}
