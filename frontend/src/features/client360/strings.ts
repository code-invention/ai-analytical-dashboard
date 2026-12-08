export const client360Strings = {
  loadFailed: "Could not load this client.",
  notFound: "This client does not exist.",
  noLinkedRecord: "No linked record",
  noLinkedRecordFor: (source: string) =>
    `${source} has no confirmed link for this client. Confirm a link on the mapping screen to see data here.`,
  pageMeta: (linked: number, total: number) =>
    `${linked} of ${total} sources linked`,
  sourcesLabel: "Linked sources",
  badgeLinked: (source: string, records: string[]) =>
    records.length === 0
      ? `${source}: linked`
      : `${source}: linked · ${records.length === 1 ? records[0] : `${records.length} records`}`,
  recordsTitle: "Source records",
  noLinks: "No source record is linked to this client yet.",
  noProjects: "No projects yet",
  placeholder: "–",
  hoursValue: (n: string) => `${n} h`,
  badgeUnlinked: (source: string) => `${source}: no linked record`,
  hoursTitle: "Hours per person (MOCO)",
  hoursChart: "Hours per person chart",
  hoursStat: "Hours",
  hoursStatSub: "Total across all people",
  dealsTitle: "Open deals (HubSpot)",
  dealsStat: "Open deals",
  noDealAmount: "No amounts set",
  deliveryTitle: "Jira delivery health",
  deliveryStat: "Delivery health",
  deliveryOverdue: "Overdue issues",
  healthy: "Healthy",
  atRisk: "At risk",
  linkedStat: "Linked records",
  linkedStatSub: (n: number) =>
    `${n} ${n === 1 ? "source" : "sources"} with data`,
  teamosTitle: "TeamOS projects",
  teamosEmpty:
    "No TeamOS project names this client yet. A project shows here when the Client property of its row in the TeamOS projects database names this client.",
  projectsTitle: "Projects",
  projectsMeta: (n: number) => `${n} from TeamOS`,
  projectCount: (n: number) => (n === 1 ? "1 project" : `${n} projects`),
  noStatus: "No status",
  seeAllProjects: "See all projects",
  projectStatus: (status: string) => `Status: ${status}`,
  hoursColumns: ["Person", "Hours"],
  dealsColumns: ["Deal", "Stage", "Amount", "Close date"],
  deliveryColumns: [
    "Project",
    "Open issues",
    "Overdue",
    "Overdue share",
    "Sprint completion",
    "Open bugs",
  ],
  sources: { moco: "MOCO", jira: "Jira", teamos: "TeamOS", hubspot: "HubSpot" },
  openLink: (title: string) => `Open ${title} in TeamOS`,
  openRecord: (source: string, name: string) => `Open ${name} in ${source}`,
  edited: (date: string) => `edited ${date}`,
  started: (date: string) => `Started ${date}`,
  projectLinkLabels: {
    prd: "PRD",
    figma: "Figma",
    githubBackend: "GitHub backend",
    githubFrontend: "GitHub frontend",
    board: "Board",
    sharedFolder: "Shared folder",
    teamsChannel: "Teams channel",
  },
  projectLinks: (project: string) => `Links of ${project}`,
  sections: {
    overview: "Overview",
    successCriteria: "Success criteria",
    businessValue: "Business value",
  },
  showMore: "Show more",
  showLess: "Show less",
  showMoreOf: (section: string, project: string) =>
    `Show more of ${section} of ${project}`,
  showLessOf: (section: string, project: string) =>
    `Show less of ${section} of ${project}`,
  openProjectLink: (label: string, project: string) =>
    `Open ${label} of ${project} (new tab)`,
};

export const clientListStrings = {
  title: "Clients",
  count: (n: number) => (n === 1 ? "1 client" : `${n} clients`),
  searchLabel: "Search clients",
  searchPlaceholder: "Search by client name",
  tableCaption: "Clients",
  columnClient: "Client",
  range: (from: number, to: number, total: number) =>
    `${from}–${to} of ${total}`,
  previous: "Previous",
  next: "Next",
  paginationLabel: "Clients pagination",
  emptyTitle: "No clients yet",
  emptyBodyAdmin:
    "No clients exist yet. You create clients from a data source.",
  emptyBody:
    "No clients exist yet. An Admin creates the clients from the data sources.",
  noMatchTitle: "No client matches your search",
  noMatchBody: "Check the spelling or search for a shorter name.",
  loadFailedTitle: "Could not load the clients.",
  loadFailedBody: "Try again in a moment.",
};
