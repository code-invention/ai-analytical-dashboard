import { useEffect, useId, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { client360Strings as cs } from "./strings";

// Plain text (React escapes it), line breaks kept, clamped to 4 lines. The button shows exactly
// when the clamped block overflows, measured after render and on every resize (REQ-030, REQ-076).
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
        className={`whitespace-pre-wrap break-words text-body text-text-primary ${open ? "" : "line-clamp-4"}`}
      >
        {text}
      </div>
      {(overflowing || open) && (
        <Button
          type="button"
          variant="ghost"
          size="sm"
          className="mt-1"
          aria-expanded={open}
          aria-controls={id}
          aria-label={open ? showLessLabel : showMoreLabel}
          onClick={() => setOpen((v) => !v)}
        >
          {open ? cs.showLess : cs.showMore}
        </Button>
      )}
    </>
  );
}
