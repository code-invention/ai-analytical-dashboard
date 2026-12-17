import {
  AlignLeft,
  ArrowUpRight,
  CalendarDays,
  Code,
  FileText,
  Folder,
  FolderKanban,
  MessagesSquare,
  PenTool,
  SquareKanban,
  Target,
  TrendingUp,
  Users,
  type LucideIcon,
} from "lucide-react";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { PROJECT_LINK_KEYS, type Client360, type ProjectLinkKey } from "./api";
import { DataTable } from "./DataTable";
import { ExpandableText } from "./ExpandableText";
import { safeHref } from "./safe-href";
import { client360Strings as cs } from "./strings";

export type Project = Extract<
  Client360["teamos"],
  { status: "ok" }
>["projects"][number];

const overline =
  "flex items-center gap-2 font-mono text-overline uppercase text-text-secondary";

// A date as "9 Sep 2026". Notion dates are UTC days, so the zone is fixed; a text that is no date shows as it is.
export function day(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleDateString("en-GB", { dateStyle: "medium", timeZone: "UTC" });
}

// The badge always shows the status word; the colour only supports it.
function statusTone(status: string) {
  const s = status.toLowerCase();
  if (/done|complete|closed|finished|live|delivered/.test(s)) return "success" as const;
  if (/hold|paused|blocked|risk|delayed/.test(s)) return "warning" as const;
  if (/progress|active|ongoing|running|development/.test(s)) return "info" as const;
  return "neutral" as const;
}

// The body slot is for the parts of AIAD-397 to AIAD-399 (links, text sections, team table).
export function ProjectCard({
  project: p,
  children,
}: {
  project: Project;
  children?: ReactNode;
}) {
  const href = safeHref(p.url);
  return (
    <Card className="flex flex-col gap-5">
      <div className="flex items-start justify-between gap-4">
        <div className="flex min-w-0 items-start gap-3">
          <span
            aria-hidden="true"
            className="flex size-10 shrink-0 items-center justify-center rounded-md bg-bg-brand-subtle text-text-link"
          >
            <FolderKanban className="size-5" />
          </span>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <h3 className="text-heading-3 text-text-primary">{p.name}</h3>
              {p.status && (
                <Badge status={statusTone(p.status)}>
                  <span className="sr-only">{cs.statusPrefix}</span>
                  {p.status}
                </Badge>
              )}
            </div>
            {(p.startDate || p.lastEditedAt) && (
              <p className="mt-1 flex flex-wrap items-center gap-2 text-caption text-text-muted">
                <CalendarDays aria-hidden="true" className="size-3.5" />
                {p.startDate && <span>{cs.started(day(p.startDate))}</span>}
                {p.startDate && p.lastEditedAt && (
                  <span aria-hidden="true">·</span>
                )}
                {p.lastEditedAt && <span>{cs.edited(day(p.lastEditedAt))}</span>}
              </p>
            )}
          </div>
        </div>
        {href && (
          <Button asChild variant="secondary" size="sm" className="shrink-0">
            <a
              href={href}
              target="_blank"
              rel="noopener noreferrer"
              aria-label={cs.openLink(p.name)}
            >
              {cs.openInTeamos}
              <ArrowUpRight aria-hidden="true" className="size-4" />
            </a>
          </Button>
        )}
      </div>
      <ProjectLinks project={p} />
      <ProjectTexts project={p} />
      <ProjectTeam project={p} />
      {children}
    </Card>
  );
}

const LINK_ICONS: Record<ProjectLinkKey, LucideIcon> = {
  prd: FileText,
  figma: PenTool,
  githubBackend: Code,
  githubFrontend: Code,
  board: SquareKanban,
  sharedFolder: Folder,
  teamsChannel: MessagesSquare,
};

// One link per stored URL; safeHref drops anything that is not http(s).
function ProjectLinks({ project: p }: { project: Project }) {
  const links = PROJECT_LINK_KEYS.flatMap((key) => {
    const href = safeHref(p.links?.[key] ?? null);
    return href ? [{ key, href, label: cs.projectLinkLabels[key] }] : [];
  });
  if (links.length === 0) return null;
  return (
    <ul className="flex flex-wrap gap-2" aria-label={cs.projectLinks(p.name)}>
      {links.map(({ key, href, label }) => {
        const Icon = LINK_ICONS[key];
        return (
          <li key={key}>
            <Button asChild variant="secondary" size="sm">
              <a
                href={href}
                target="_blank"
                rel="noopener noreferrer"
                aria-label={cs.openProjectLink(label, p.name)}
              >
                <Icon aria-hidden="true" className="size-4 text-text-secondary" />
                {label}
                <ArrowUpRight aria-hidden="true" className="size-3.5 text-text-muted" />
              </a>
            </Button>
          </li>
        );
      })}
    </ul>
  );
}

const COLUMNS = ["", "", "md:grid-cols-2", "md:grid-cols-3"];

// One tinted panel per text section, side by side; a missing one is not shown (older rows have none).
function ProjectTexts({ project: p }: { project: Project }) {
  const items = [
    { key: "overview", label: cs.sections.overview, text: p.overview, Icon: AlignLeft },
    { key: "successCriteria", label: cs.sections.successCriteria, text: p.successCriteria, Icon: Target },
    { key: "businessValue", label: cs.sections.businessValue, text: p.businessValue, Icon: TrendingUp },
  ].filter((i) => typeof i.text === "string" && i.text.trim() !== "");
  if (items.length === 0) return null;
  return (
    <div className={`grid grid-cols-1 gap-4 ${COLUMNS[items.length]}`}>
      {items.map(({ key, label, text, Icon }) => (
        <div key={key} className="min-w-0 rounded-lg bg-bg-subtle p-4">
          <h4 className={`mb-2 ${overline}`}>
            <Icon aria-hidden="true" className="size-3.5 text-action-primary" />
            {label}
          </h4>
          <ExpandableText
            text={text as string}
            showMoreLabel={cs.showMoreOf(label, p.name)}
            showLessLabel={cs.showLessOf(label, p.name)}
          />
        </div>
      ))}
    </div>
  );
}

// The team table; the region scrolls on its own, so the page never scrolls sideways (REQ-076).
function ProjectTeam({ project: p }: { project: Project }) {
  const rows = (p.team ?? []).map((r) => [r.role, r.name, r.responsibilities]);
  if (rows.length === 0) return null;
  const caption = cs.teamCaption(p.name);
  return (
    <div>
      <h4 className={`mb-2 ${overline}`}>
        <Users aria-hidden="true" className="size-3.5 text-action-primary" />
        {cs.teamTitle}
        <span className="font-sans normal-case tracking-normal text-text-muted">
          {cs.peopleCount(rows.length)}
        </span>
      </h4>
      <div
        role="region"
        aria-label={caption}
        // A scroll region must take focus, or a keyboard user cannot scroll it (WCAG 2.1.1).
        // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex
        tabIndex={0}
        className="overflow-x-auto rounded-lg border border-border-default"
      >
        <DataTable
          caption={caption}
          columns={cs.teamColumns}
          numeric={[false, false, false]}
          rows={rows}
        />
      </div>
    </div>
  );
}

export function ProjectsSection({ projects }: { projects: Project[] }) {
  return (
    <section
      id="client-projects"
      aria-labelledby="client-projects-title"
      className="mb-6"
    >
      <div className="mb-4 flex items-baseline gap-3">
        <h2
          id="client-projects-title"
          className="text-heading-2 text-text-primary"
        >
          {cs.projectsTitle}
        </h2>
        <p className="text-caption text-text-muted">
          {cs.projectsMeta(projects.length)}
        </p>
      </div>
      <div className="grid grid-cols-1 gap-6">
        {projects.map((p) => (
          <ProjectCard key={p.projectId} project={p} />
        ))}
      </div>
    </section>
  );
}

// Count per status, sorted by count (high first), then by name; no status counts as "No status".
export function statusCounts(projects: Project[]): [string, number][] {
  const counts = new Map<string, number>();
  for (const p of projects) {
    const s = p.status ?? cs.noStatus;
    counts.set(s, (counts.get(s) ?? 0) + 1);
  }
  return [...counts].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
}
