import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { PROJECT_LINK_KEYS, type Client360 } from "./api";
import { DataTable } from "./DataTable";
import { ExpandableText } from "./ExpandableText";
import { safeHref } from "./safe-href";
import { client360Strings as cs } from "./strings";

type Project = Extract<
  Client360["teamos"],
  { status: "ok" }
>["projects"][number];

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
    <Card>
      <CardHeader
        title={
          href ? (
            <a
              className="text-text-link underline"
              href={href}
              aria-label={cs.openLink(p.name)}
            >
              {p.name}
            </a>
          ) : (
            p.name
          )
        }
        actions={
          p.status ? <Badge>{cs.projectStatus(p.status)}</Badge> : undefined
        }
        className="mb-2"
      />
      {(p.startDate || p.lastEditedAt) && (
        <p className="flex gap-2 text-caption text-text-muted">
          {p.startDate && <span>{cs.started(p.startDate)}</span>}
          {p.startDate && p.lastEditedAt && <span aria-hidden="true">·</span>}
          {p.lastEditedAt && (
            <span>{cs.edited(p.lastEditedAt.slice(0, 10))}</span>
          )}
        </p>
      )}
      <ProjectLinks project={p} />
      <ProjectTexts project={p} />
      <ProjectTeam project={p} />
      {children}
    </Card>
  );
}

// One link per stored URL; safeHref drops anything that is not http(s).
function ProjectLinks({ project: p }: { project: Project }) {
  const links = PROJECT_LINK_KEYS.flatMap((key) => {
    const href = safeHref(p.links?.[key] ?? null);
    return href ? [{ key, href, label: cs.projectLinkLabels[key] }] : [];
  });
  if (links.length === 0) return null;
  return (
    <ul className="mt-3 flex flex-wrap gap-2" aria-label={cs.projectLinks(p.name)}>
      {links.map(({ key, href, label }) => (
        <li key={key}>
          <Button asChild variant="ghost" size="sm">
            <a
              href={href}
              target="_blank"
              rel="noopener noreferrer"
              aria-label={cs.openProjectLink(label, p.name)}
            >
              {label}
            </a>
          </Button>
        </li>
      ))}
    </ul>
  );
}

// Three plain-text sections side by side; a missing one is not shown (older rows have none).
function ProjectTexts({ project: p }: { project: Project }) {
  const items = [
    { key: "overview", label: cs.sections.overview, text: p.overview },
    { key: "successCriteria", label: cs.sections.successCriteria, text: p.successCriteria },
    { key: "businessValue", label: cs.sections.businessValue, text: p.businessValue },
  ].filter((i) => typeof i.text === "string" && i.text.trim() !== "");
  if (items.length === 0) return null;
  return (
    <div className="mt-4 grid grid-cols-1 gap-6 md:grid-cols-3">
      {items.map((i) => (
        <div key={i.key} className="min-w-0">
          <h4 className="mb-1 text-label text-text-secondary">{i.label}</h4>
          <ExpandableText
            text={i.text as string}
            showMoreLabel={cs.showMoreOf(i.label, p.name)}
            showLessLabel={cs.showLessOf(i.label, p.name)}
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
    <div
      role="region"
      aria-label={caption}
      // A scroll region must take focus, or a keyboard user cannot scroll it (WCAG 2.1.1).
      // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex
      tabIndex={0}
      className="mt-4 overflow-x-auto rounded-md border border-border-default"
    >
      <DataTable
        caption={caption}
        columns={cs.teamColumns}
        numeric={[false, false, false]}
        rows={rows}
      />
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

export function TeamosSummary({ projects }: { projects: Project[] }) {
  return (
    <div>
      <p className="text-body font-medium text-text-primary">
        {cs.projectCount(projects.length)}
      </p>
      <ul className="my-3 space-y-1">
        {statusCounts(projects).map(([status, n]) => (
          <li
            key={status}
            className="flex justify-between text-body text-text-secondary"
          >
            <span>{status}</span>
            <span className="font-mono">{n}</span>
          </li>
        ))}
      </ul>
      <a className="text-body text-text-link underline" href="#client-projects">
        {cs.seeAllProjects}
      </a>
    </div>
  );
}
