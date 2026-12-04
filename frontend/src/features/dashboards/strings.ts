// Dashboard filter copy (REQ-083: English only).
export const filterStrings = {
  label: 'Dashboard filters',
  dateFrom: 'From',
  dateTo: 'To',
  clients: 'Client IDs',
  clientsHint: 'Comma-separated client IDs. Leave empty to include all clients.',
  rangeLabel: 'Date range',
  preset30: '30 days',
  preset90: '90 days',
  preset12m: '12 months',
  presetCustom: 'Custom',
  apply: 'Apply filters',
  applyShort: 'Apply',
  clearShort: 'Clear',
  clear: 'Clear filters',
  invalidClients: 'Enter client IDs as valid UUIDs, separated by commas.',
  invalidRange: 'The start date must not be after the end date.',
  notApplicable: 'Filter does not apply',
  dataLoading: 'Loading the widget data',
};

// Dashboards list page copy (AIAD-317).
export const listStrings = {
  tabsLabel: 'Dashboard lists',
  newDashboard: 'New dashboard',
  dialogTitle: 'New dashboard',
  titleLabel: 'Title',
  titleRequired: 'Enter a title.',
  createFailed: 'Could not create the dashboard. Try again.',
  prebuilt: 'Prebuilt',
  emptyMineTitle: 'No dashboards yet',
  emptyMineBody: 'Create a dashboard to start tracking your metrics.',
  emptySharedTitle: 'Nothing shared with you yet',
  emptySharedBody: 'Dashboards that colleagues share with you appear here.',
  loadFailedTitle: 'Could not load the dashboards',
  loadFailedBody: 'Check your connection and try again.',
  count: (n: number) => `${n} ${n === 1 ? 'dashboard' : 'dashboards'}`,
};
