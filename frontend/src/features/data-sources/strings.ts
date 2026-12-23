import type { SourceId } from './api';

const sourceNames: Record<SourceId, string> = { moco: 'MOCO', teamos: 'Notion', jira: 'Jira', asana: 'Asana', hubspot: 'HubSpot' };
// One short line under the name: what the product is.
const sourceKinds: Record<SourceId, string> = {
  moco: 'Time tracking',
  teamos: 'Projects and pages',
  jira: 'Issue tracking',
  asana: 'Work management',
  hubspot: 'CRM',
};
// A card without access says what the source brings.
const sourceImports: Record<SourceId, string> = {
  moco: 'Imports users, absences and time entries.',
  teamos: 'Imports the projects and the shared pages.',
  jira: 'Imports projects, issues and sprints.',
  asana: 'Imports projects and tasks.',
  hubspot: 'Imports companies, deals and owners.',
};
// [singular, plural] per entity key that the backend counts.
const entityNames: Record<string, [string, string]> = {
  time_entry: ['time entry', 'time entries'],
  user: ['person', 'people'],
  absence: ['absence', 'absences'],
  project: ['project', 'projects'],
  customer: ['customer', 'customers'],
  issue: ['issue', 'issues'],
  issue_status_change: ['issue status change', 'issue status changes'],
  sprint: ['sprint', 'sprints'],
  task: ['task', 'tasks'],
  company: ['company', 'companies'],
  deal: ['deal', 'deals'],
  deal_company: ['deal-company link', 'deal-company links'],
  pipeline_stage: ['pipeline stage', 'pipeline stages'],
  contact: ['contact', 'contacts'],
  owner: ['owner', 'owners'],
  client: ['client', 'clients'],
  document: ['document', 'documents'],
  employment: ['employment record', 'employment records'],
  planned_billing: ['planned billing item', 'planned billing items'],
  invoice: ['invoice', 'invoices'],
  cost_rate: ['cost rate', 'cost rates'],
};
const pluralRules = new Intl.PluralRules('en-US');
const entityName = (entity: string, n: number) => {
  const names = Object.hasOwn(entityNames, entity) ? entityNames[entity] : undefined;
  if (!names) return entity.replace(/_/g, ' ');
  return pluralRules.select(n) === 'one' ? names[0] : names[1];
};

export const dataSourcesStrings = {
  title: 'Data sources',
  meta: (admin: boolean, uploads: boolean) =>
    admin
      ? uploads
        ? 'Connect your tools, check that each source syncs, and upload files.'
        : 'Connect your tools and check that each source syncs.'
      : 'Upload a file and use it as a dataset.',
  noAccessTitle: 'Only Admins and Management users can open this page.',
  noAccessBody: 'Your account does not have the Admin role or the Management role. Ask an Admin of your workspace for help.',
  mapClients: 'Map clients',
  mapProjects: 'Map projects',
  mapPeople: 'Map people',
  sourceName: (source: SourceId) => sourceNames[source],
  sourceKind: (source: SourceId) => sourceKinds[source],
  sourceImports: (source: SourceId) => sourceImports[source],
  statusNotConnected: 'Not connected',
  statusConnected: 'Connected',
  statusFailed: 'Sync failed',
  paused: 'Sync paused',
  lastSync: (time: string) => `Last sync: ${time}`,
  notSynced: 'Not synced yet',
  noRecords: 'No records yet',
  counts: (counts: Record<string, number>) =>
    Object.entries(counts)
      .map(([entity, n]) => `${n.toLocaleString('en-US')} ${entityName(entity, n)}`)
      .join(' · '),
  // The same counts as figures: the number and the name of the entity type apart.
  countItems: (counts: Record<string, number>) =>
    Object.entries(counts).map(([entity, n]) => ({ entity, value: n.toLocaleString('en-US'), label: entityName(entity, n) })),
  importScheduled: (time: string | null) => (time ? `First import scheduled for ${time}` : 'First import scheduled'),
  importRunning: 'First import running',
  connect: 'Connect',
  manage: 'Manage',
  cardAction: (action: string, name: string) => `${action} ${name}`,
  loadFailedTitle: 'Could not load the data sources.',
  // After "Remove access", when the provider can still list the AIAD connection (REQ-095). The server gives the text.
  removeWarningTitle: 'Remove the AIAD connection in the source too.',
  closeMessage: 'Close the message',
  loadFailedBody: 'Check your connection and try again.',
  retry: 'Try again',
  standardDashboards: {
    waiting: 'AIAD creates the standard dashboard after the first import.',
    missing: 'The standard dashboard is not on the Dashboards page.',
    createNow: 'Create now',
    created: 'The standard dashboard is ready: Management Overview.',
    failed: 'AIAD could not create the standard dashboard.',
    retryFailed: 'AIAD could not start a new try. Try again later.',
    retry: 'Try again',
  },
  importFailed: 'The import stopped before it finished.',
  retryFailed: 'Could not start the import. Try again in a moment.',
  reviewClients: (n: number) => `Review clients (${n})`,
  reviewClientsFor: (name: string, n: number) => `Review clients (${n}) from ${name}`,
};

export const reviewStrings = {
  title: 'Review clients',
  meta: (name: string) => `Choose the ${name} records that AIAD turns into clients.`,
  back: 'Back to Data sources',
  tableCaption: (name: string) => `${name} records`,
  columnName: 'Name',
  selectRecord: (name: string) => `Select ${name}`,
  groupHint: 'These names look alike. AIAD creates one client and suggests the others as links.',
  lookalike: (name: string) => `This name looks like ${name}. AIAD creates one client and suggests this record as a link.`,
  existing: (name: string) => `Looks like the client ${name}`,
  noneTitle: 'No records to review',
  noneBody: 'Every client record has a client or a link already.',
  loadFailedTitle: 'Could not load the records.',
  loadFailedBody: 'Check your connection and try again.',
  retry: 'Try again',
  create: (name: string) => `Create clients from ${name}`,
  selectedCount: (n: number) => `${n} selected`,
  summary: (created: number, unchanged: number) =>
    `AIAD created ${created} ${created === 1 ? 'client' : 'clients'}. ${unchanged} ${unchanged === 1 ? 'record' : 'records'} did not change.`,
  createFailed: 'Could not create the clients. Try again in a moment.',
  createRejected: 'AIAD could not accept this selection. Change the selection or reload the page.',
  createPartial: (created: number) =>
    `AIAD created ${created} ${created === 1 ? 'client' : 'clients'} before the error. The list shows the records that are left.`,
  unknownSource: 'This source has no client records to review.',
};
