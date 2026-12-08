import type { SourceId } from './api';

const sourceNames: Record<SourceId, string> = { moco: 'MOCO', teamos: 'TeamOS', jira: 'Jira', hubspot: 'HubSpot' };
const entityNames: Record<string, string> = {
  time_entry: 'time entries',
  user: 'people',
  absence: 'absences',
  project: 'projects',
  customer: 'customers',
  issue: 'issues',
  company: 'companies',
  deal: 'deals',
  contact: 'contacts',
};

export const dataSourcesStrings = {
  title: 'Data sources',
  meta: 'Connect your tools and check that each source syncs.',
  sourceName: (source: SourceId) => sourceNames[source],
  statusNotConnected: 'Not connected',
  statusConnected: 'Connected',
  statusFailed: 'Sync failed',
  paused: 'Sync paused',
  lastSync: (time: string) => `Last sync: ${time}`,
  notSynced: 'Not synced yet',
  noRecords: 'No records yet',
  counts: (counts: Record<string, number>) =>
    Object.entries(counts)
      .map(([entity, n]) => `${n.toLocaleString('en-US')} ${entityNames[entity] ?? `${entity.replace(/_/g, ' ')}s`}`)
      .join(' · '),
  importScheduled: (time: string | null) => (time ? `First import scheduled for ${time}` : 'First import scheduled'),
  importRunning: 'First import running',
  connect: 'Connect',
  manage: 'Manage',
  cardAction: (action: string, name: string) => `${action} ${name}`,
  loadFailedTitle: 'Could not load the data sources.',
  loadFailedBody: 'Check your connection and try again.',
  retry: 'Try again',
  importFinished: (day: string, time: string, counts: string) =>
    `Import finished on ${day} at ${time}${counts ? `: ${counts}` : ''}.`,
  importFailed: 'The import stopped. It continues where it stopped.',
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
  lookalike: (name: string) => `Looks like the client ${name}`,
  existing: (name: string) => `Already an AIAD client: ${name}`,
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
  unknownSource: 'This source has no client records to review.',
};
