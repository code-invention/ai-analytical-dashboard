import type { SourceId } from './api';

const sourceNames: Record<SourceId, string> = { moco: 'MOCO', teamos: 'TeamOS', jira: 'Jira', hubspot: 'HubSpot' };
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
  company: ['company', 'companies'],
  deal: ['deal', 'deals'],
  deal_company: ['deal-company link', 'deal-company links'],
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
  const names = entityNames[entity];
  if (!names) return entity.replace(/_/g, ' ');
  return pluralRules.select(n) === 'one' ? names[0] : names[1];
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
      .map(([entity, n]) => `${n.toLocaleString('en-US')} ${entityName(entity, n)}`)
      .join(' · '),
  importScheduled: (time: string | null) => (time ? `First import scheduled for ${time}` : 'First import scheduled'),
  importRunning: 'First import running',
  connect: 'Connect',
  manage: 'Manage',
  cardAction: (action: string, name: string) => `${action} ${name}`,
  loadFailedTitle: 'Could not load the data sources.',
  loadFailedBody: 'Check your connection and try again.',
  retry: 'Try again',
  standardDashboards: {
    waiting: 'AIAD creates the standard dashboards after the first import.',
    created: 'The standard dashboards are ready: Management Overview, Capacity and Delivery.',
    failed: 'AIAD could not create the standard dashboards.',
    retryFailed: 'AIAD could not start a new try. Try again later.',
    retry: 'Try again',
  },
};
