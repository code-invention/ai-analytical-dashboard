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
  mapClients: 'Map clients',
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
};
