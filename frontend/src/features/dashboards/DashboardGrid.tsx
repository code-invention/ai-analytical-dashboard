import { useState, type ReactNode } from 'react';
import { LayoutGrid } from 'lucide-react';
import { GridLayout, useContainerWidth, verticalCompactor, type Layout } from 'react-grid-layout';
import { EmptyState } from '@/components/ui/empty-state';
import { gridStrings as s } from '@/strings';
import { useSaveLayout, type DashboardWidget } from './api';
import { applyAction, compactLayout, sameLayout, COLS, type LayoutAction } from './layout';
import { MetricMark } from '@/widgets/MetricMark';
import { WidgetFrame } from './WidgetFrame';

const ROW_HEIGHT = 80;

const DEFAULT_SIZE = { w: 4, h: 3 };

interface Props {
  dashboardId: string;
  widgets: DashboardWidget[];
  // False on a dashboard shared view-only: no drag, resize or keyboard control.
  editable: boolean;
  // Shows the layout buttons on each widget (the "Arrange" mode); drag and resize follow `editable`.
  arrange?: boolean;
  // Called from the "Remove widget" button of the Arrange mode.
  onRemove?: (widget: DashboardWidget) => void;
  renderWidget: (widget: DashboardWidget) => ReactNode;
  // A mark in the title row of a widget, for example "New" in a preview.
  renderBadge?: (widget: DashboardWidget) => ReactNode;
}

function initialLayout(widgets: DashboardWidget[]): Layout {
  return compactLayout(
    widgets.map((w) => ({
      i: w.id,
      x: w.x,
      y: w.y,
      w: w.spec.layout?.w ?? DEFAULT_SIZE.w,
      h: w.spec.layout?.h ?? DEFAULT_SIZE.h,
    })),
  );
}

export function DashboardGrid({
  dashboardId,
  widgets,
  editable,
  arrange = false,
  onRemove,
  renderWidget,
  renderBadge,
}: Props) {
  const { width, containerRef } = useContainerWidth();
  const [layout, setLayout] = useState(() => initialLayout(widgets));
  const [announcement, setAnnouncement] = useState('');
  const save = useSaveLayout(dashboardId);

  const titleOf = (id: string) => widgets.find((w) => w.id === id)?.spec.title ?? '';

  const commit = (next: Layout, changedId?: string) => {
    if (sameLayout(layout, next)) return;
    setLayout(next);
    const item = next.find((l) => l.i === changedId);
    const placed = item ? s.placed(titleOf(item.i), item.x, item.y, item.w, item.h) : '';
    setAnnouncement(placed);
    save.mutate(next, {
      onSuccess: () => setAnnouncement(`${placed} ${s.saved}`.trim()),
      onError: () => setAnnouncement(s.saveFailed),
    });
  };

  const onAction = (id: string) => (action: LayoutAction) => commit(applyAction(layout, id, action), id);

  if (widgets.length === 0) {
    return <EmptyState headingLevel={2} icon={<LayoutGrid className="size-5" strokeWidth={1.75} />} title={s.empty} />;
  }

  return (
    <div ref={containerRef} role="region" aria-label={s.gridLabel}>
      <GridLayout
        width={width}
        layout={layout}
        compactor={verticalCompactor}
        gridConfig={{
          cols: COLS,
          rowHeight: ROW_HEIGHT,
          margin: [20, 20],
          containerPadding: [0, 0],
          maxRows: Infinity,
        }}
        dragConfig={{
          enabled: editable,
          handle: '.widget-drag-handle',
          cancel: 'button',
          bounded: false,
          threshold: 3,
        }}
        resizeConfig={{ enabled: editable, handles: ['se'] }}
        onDragStop={(next, item) => commit(next as Layout, item?.i)}
        onResizeStop={(next, item) => commit(next as Layout, item?.i)}
      >
        {widgets.map((widget) => (
          <div key={widget.id} className={editable ? 'widget-drag-handle' : undefined}>
            <WidgetFrame
              title={widget.spec.title}
              icon={<MetricMark metric={widget.spec.query.metric} aiQuery={widget.spec.query.ai_query === true} />}
              badge={renderBadge?.(widget)}
              draggable={editable}
              onAction={editable && arrange ? onAction(widget.id) : undefined}
              onRemove={editable && arrange && onRemove ? () => onRemove(widget) : undefined}
            >
              {renderWidget(widget)}
            </WidgetFrame>
          </div>
        ))}
      </GridLayout>
      <p role="status" aria-live="polite" className="sr-only">
        {announcement}
      </p>
    </div>
  );
}
