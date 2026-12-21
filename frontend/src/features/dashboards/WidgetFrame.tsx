import {
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  ChevronsDownUp,
  ChevronsLeftRight,
  ChevronsRightLeft,
  ChevronsUpDown,
  GripVertical,
  Trash2,
  type LucideIcon,
} from 'lucide-react';
import { useEffect, useState, type ReactNode } from 'react';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { gridStrings as s } from '@/strings';
import { WidgetActionsContext } from '@/widgets/WidgetActions';
import { manageStrings as ms } from './strings';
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
  // A small tile before the title that says what the widget measures.
  icon?: ReactNode;
  // A short mark after the title, for example "New" in a preview.
  badge?: ReactNode;
  // True when the user can drag the widget: the title row shows a grip.
  draggable?: boolean;
  // Undefined when the layout controls are off (view-only, or Arrange not pressed).
  onAction?: (action: LayoutAction) => void;
  // Shows with the layout controls, so a view-only user never sees it.
  onRemove?: () => void;
}

// True while the content of the box is larger than the box, so the box scrolls.
function useOverflow() {
  const [box, setBox] = useState<HTMLDivElement | null>(null);
  const [overflows, setOverflows] = useState(false);
  useEffect(() => {
    if (!box || typeof ResizeObserver === 'undefined') return;
    // The observer reports once at the start and again when the box or its content changes size.
    const observer = new ResizeObserver(() =>
      setOverflows(box.scrollHeight > box.clientHeight + 1 || box.scrollWidth > box.clientWidth + 1),
    );
    observer.observe(box);
    if (box.firstElementChild) observer.observe(box.firstElementChild);
    return () => observer.disconnect();
  }, [box]);
  return [setBox, overflows] as const;
}

export function WidgetFrame({ title, children, icon, badge, draggable = false, onAction, onRemove }: Props) {
  // The widget puts its own controls (for example "Show as table") into the title row of the frame.
  const [actionsSlot, setActionsSlot] = useState<HTMLElement | null>(null);
  const [setBody, scrolls] = useOverflow();
  return (
    <Card
      role="article"
      aria-label={title}
      className="group/frame flex h-full flex-col p-0 transition-[border-color,box-shadow] hover:border-border-strong hover:shadow-sm"
    >
      <div className="flex min-h-12 shrink-0 items-center gap-2.5 px-5 pt-4">
        {icon}
        <h2 className="min-w-0 flex-1 truncate text-subhead text-text-primary">{title}</h2>
        {badge}
        <div ref={setActionsSlot} className="flex shrink-0 items-center gap-1.5" />
        {draggable && (
          <GripVertical
            aria-hidden="true"
            className="size-4 shrink-0 text-text-disabled opacity-0 transition-opacity group-hover/frame:opacity-100"
            strokeWidth={1.75}
          />
        )}
      </div>
      {onAction && (
        <div
          role="group"
          aria-label={s.controlsLabel(title)}
          className="mx-5 mt-2 flex flex-wrap gap-0.5 rounded-md bg-bg-subtle p-1"
        >
          {CONTROLS.map(({ action, label, icon: Icon }) => (
            <Button
              key={action}
              type="button"
              variant="ghost"
              size="sm"
              aria-label={label}
              title={label}
              onClick={() => onAction(action)}
              className="px-1.5 hover:bg-bg-surface hover:shadow-xs"
            >
              <Icon aria-hidden="true" className="size-4" strokeWidth={1.75} />
            </Button>
          ))}
          {onRemove && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              aria-label={ms.removeWidget}
              title={ms.removeWidget}
              onClick={onRemove}
              className="ml-auto px-1.5 hover:bg-error-bg hover:text-error-fg"
            >
              <Trash2 aria-hidden="true" className="size-4" strokeWidth={1.75} />
            </Button>
          )}
        </div>
      )}
      <div
        ref={setBody}
        // A scroll region must take focus, or a keyboard user cannot scroll it (WCAG 2.1.1). A widget that
        // fits its frame adds no tab stop.
        {...(scrolls && { role: 'group', 'aria-label': s.contentLabel(title), tabIndex: 0 })}
        className="min-h-0 flex-1 overflow-auto px-5 pb-5 pt-3 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-action-primary"
      >
        <WidgetActionsContext.Provider value={actionsSlot}>{children}</WidgetActionsContext.Provider>
      </div>
    </Card>
  );
}
