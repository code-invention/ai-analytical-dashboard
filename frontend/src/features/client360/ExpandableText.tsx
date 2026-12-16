import { ChevronDown, ChevronUp } from "lucide-react";
import { Fragment, useEffect, useId, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { client360Strings as cs } from "./strings";

type Block =
  | { kind: "text"; text: string }
  | { kind: "gap" }
  | { kind: "list"; items: { level: number; text: string }[] };

const BULLET = /^(\s*)[-*•]\s+(.*)$/;
const INDENT = ["", "pl-4", "pl-8", "pl-12"];

// A line that starts with "-", "*" or "•" is a list item; two spaces of indent are one level.
// Every other line is plain text. The text itself is never changed.
export function toBlocks(text: string): Block[] {
  const blocks: Block[] = [];
  for (const line of text.trim().split("\n")) {
    const bullet = BULLET.exec(line);
    const last = blocks[blocks.length - 1];
    if (bullet) {
      const item = {
        level: Math.min(INDENT.length - 1, Math.floor(bullet[1]!.replace(/\t/g, "  ").length / 2)),
        text: bullet[2]!,
      };
      if (last?.kind === "list") last.items.push(item);
      else blocks.push({ kind: "list", items: [item] });
    } else if (line.trim() === "") {
      if (last && last.kind !== "gap") blocks.push({ kind: "gap" });
    } else blocks.push({ kind: "text", text: line });
  }
  return blocks;
}

// Plain text (React escapes it) as paragraphs and bullet lists, shortened to 5 lines. Every line is
// 20 px high, so the cut never goes through a line. The button shows exactly when the shortened
// block overflows, measured after render and on every resize (REQ-030, REQ-076).
export function ExpandableText({
  text,
  showMoreLabel,
  showLessLabel,
}: {
  text: string;
  showMoreLabel: string;
  showLessLabel: string;
}) {
  const id = useId();
  const ref = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const [overflowing, setOverflowing] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el || open) return;
    const measure = () => setOverflowing(el.scrollHeight > el.clientHeight);
    measure();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    return () => observer.disconnect();
  }, [text, open]);

  return (
    <>
      <div
        id={id}
        ref={ref}
        data-clamped={open ? undefined : ""}
        className={`break-words text-body leading-5 text-text-primary ${open ? "" : "max-h-25 overflow-hidden"}`}
      >
        {toBlocks(text).map((block, i) =>
          block.kind === "gap" ? (
            <div key={i} aria-hidden="true" className="h-5" />
          ) : block.kind === "text" ? (
            <p key={i} className="whitespace-pre-wrap">
              {block.text}
            </p>
          ) : (
            <ul key={i}>
              {block.items.map((item, j) => (
                <li key={j} className={`flex gap-2 ${INDENT[item.level]}`}>
                  <span
                    aria-hidden="true"
                    className={`mt-1.75 size-1.5 shrink-0 rounded-full ${item.level === 0 ? "bg-action-primary" : "border border-text-muted"}`}
                  />
                  <span className="min-w-0 whitespace-pre-wrap">{item.text}</span>
                </li>
              ))}
            </ul>
          ),
        )}
      </div>
      {(overflowing || open) && (
        <Button
          type="button"
          variant="ghost"
          size="sm"
          className="-ml-2.5 mt-2 text-text-link hover:bg-bg-muted hover:text-text-link"
          aria-expanded={open}
          aria-controls={id}
          aria-label={open ? showLessLabel : showMoreLabel}
          onClick={() => setOpen((v) => !v)}
        >
          {open ? (
            <Fragment>
              {cs.showLess}
              <ChevronUp aria-hidden="true" className="size-4" />
            </Fragment>
          ) : (
            <Fragment>
              {cs.showMore}
              <ChevronDown aria-hidden="true" className="size-4" />
            </Fragment>
          )}
        </Button>
      )}
    </>
  );
}
