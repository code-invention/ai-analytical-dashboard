import { useState, type FormEvent } from "react";
import { CircleAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useMetrics } from "@/features/metrics/api";
import type { WidgetSpec } from "@/generated/widget-spec";
import { dashboardStrings as s, metricLabel } from "@/strings";
import {
  DatasetSource,
  type WidgetSource,
} from "@/features/uploads/DatasetSource";
import { useAddWidget } from "./api";
import { Dialog } from "./Dialog";

const field =
  "mt-1 block h-9 w-full rounded-md border border-border-control bg-bg-surface px-3 aria-[invalid=true]:border-error-border";

export function AddWidgetDialog({
  dashboardId,
  onClose,
}: {
  dashboardId: string;
  onClose: () => void;
}) {
  const metrics = useMetrics();
  const add = useAddWidget(dashboardId);
  const [title, setTitle] = useState("");
  const [type, setType] = useState<WidgetSpec["type"]>("kpi");
  const [metric, setMetric] = useState("");
  const [source, setSource] = useState<WidgetSource>("metric");
  const [dataset, setDataset] = useState("");
  const [compareTo, setCompareTo] = useState("");
  const [target, setTarget] = useState("");
  const [targetInvalid, setTargetInvalid] = useState(false);
  // Only approved metrics can feed a widget.
  const approved = (metrics.data ?? []).filter(
    (m) => m.definition_status === "approved",
  );
  // A snapshot metric has no time axis, so it cannot take a comparison period.
  const supportsCompare =
    approved.find((m) => m.key === metric)?.supportsCompare === true;

  function submit(event: FormEvent) {
    event.preventDefault();
    const kpi = type === "kpi";
    const targetValue = target.trim() === "" ? null : Number(target);
    if (
      source === "metric" &&
      kpi &&
      targetValue !== null &&
      !Number.isFinite(targetValue)
    ) {
      setTargetInvalid(true);
      return;
    }
    const query =
      source === "dataset"
        ? { dataset }
        : {
            metric,
            ...(kpi &&
              supportsCompare &&
              compareTo && { compare_to: compareTo }),
            ...(kpi && targetValue !== null && { target: targetValue }),
          };
    add.mutate(
      {
        spec_version: 1,
        type,
        title: title.trim(),
        query,
        layout: { w: 4, h: 3 },
      },
      { onSuccess: onClose },
    );
  }

  return (
    <Dialog title={s.addWidgetTitle} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <label className="block">
          {s.widgetTitleLabel}
          <input
            required
            maxLength={200}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className={field}
          />
        </label>
        <label className="block">
          {s.widgetTypeLabel}
          <select
            value={type}
            onChange={(e) => setType(e.target.value as WidgetSpec["type"])}
            className={field}
          >
            {Object.entries(s.types).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <DatasetSource
          source={source}
          onSource={setSource}
          dataset={dataset}
          onDataset={setDataset}
        >
          <label className="block">
            {s.metricLabel}
            <select
              required
              value={metric}
              onChange={(e) => setMetric(e.target.value)}
              className={field}
            >
              <option value="">{s.metricPlaceholder}</option>
              {approved.map((m) => (
                <option key={m.key} value={m.key}>
                  {metricLabel(m.key)}
                </option>
              ))}
            </select>
          </label>
          {type === "kpi" && (
            <>
              {supportsCompare && (
                <>
                  <label className="block">
                    {s.compareLabel}
                    <select
                      value={compareTo}
                      onChange={(e) => setCompareTo(e.target.value)}
                      aria-describedby="compare-hint"
                      className={field}
                    >
                      <option value="">{s.compareNone}</option>
                      {Object.entries(s.compareOptions).map(
                        ([value, label]) => (
                          <option key={value} value={value}>
                            {label}
                          </option>
                        ),
                      )}
                    </select>
                  </label>
                  <p id="compare-hint" className="text-caption text-text-muted">
                    {s.compareHint}
                  </p>
                </>
              )}
              <label className="block">
                {s.targetLabel}
                <input
                  inputMode="decimal"
                  value={target}
                  onChange={(e) => {
                    setTarget(e.target.value);
                    setTargetInvalid(false);
                  }}
                  aria-invalid={targetInvalid || undefined}
                  aria-describedby={targetInvalid ? "target-error" : undefined}
                  className={field}
                />
              </label>
              {targetInvalid && (
                <p
                  id="target-error"
                  role="alert"
                  className="flex items-center gap-1.5 text-caption text-error-fg"
                >
                  <CircleAlert className="size-3.5" aria-hidden="true" />
                  {s.targetInvalid}
                </p>
              )}
            </>
          )}
          {metrics.isError && <p role="alert">{s.metricsFailed}</p>}
          {metrics.isSuccess && approved.length === 0 && <p>{s.noMetrics}</p>}
        </DatasetSource>
        {add.isError && (
          <p role="alert" className="text-error-fg">
            {s.addFailed}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={onClose}>
            {s.cancel}
          </Button>
          <Button type="submit" disabled={add.isPending}>
            {s.addWidget}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
