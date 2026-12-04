export const metricCatalogStrings = {
  count: (total: number, drafts: number) =>
    `${total} ${total === 1 ? 'metric' : 'metrics'} · ${drafts} ${drafts === 1 ? 'draft' : 'drafts'}`,
  filterLabel: 'Status',
  filterAll: 'All',
  filterApproved: 'Approved',
  filterDraft: 'Draft',
  colMetric: 'Metric',
  colKey: 'Key',
  colVersion: 'Version',
  colStatus: 'Status',
  colApproved: 'Approved',
  badgeApproved: 'Approved',
  badgeDraft: 'Draft',
  emptyFilter: 'No metric matches this filter.',
  history: 'Version history',
  approveVersion: 'Approve version',
  addDraft: 'Add draft',
};
