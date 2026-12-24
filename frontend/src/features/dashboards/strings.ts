// Dashboard filter copy (REQ-083: English only).
export const filterStrings = {
  label: 'Dashboard filters',
  dateFrom: 'From',
  dateTo: 'To',
  clients: 'Clients',
  clientsSearchHint: 'Type to search, then pick one or more clients. Leave empty to include all clients.',
  clientsLoading: 'Loading clients...',
  clientsNone: 'No clients',
  clientsError: 'The client list could not be loaded. The date filters still work.',
  clientsSelected: 'Selected clients',
  addedClient: (name: string) => `Added ${name}`,
  removedClient: (name: string) => `Removed ${name}`,
  removeClient: (name: string) => `Remove client ${name}`,
  rangeLabel: 'Period',
  periodToday: 'Today',
  periodWeek: 'This week',
  periodMonth: 'This month',
  periodYear: 'This year',
  periodAll: 'All time',
  periodCustom: 'Custom',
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
  startLegend: 'Start with',
  startCopy: 'A copy of the Management Overview',
  startCopyHint: 'All its widgets with live data. You can remove or arrange them later.',
  startWidgets: 'Widgets that I select',
  startWidgetsHint: 'Select the widgets. You can add more later.',
  titleRequired: 'Enter a title.',
  createFailed: 'Could not create the dashboard. Try again.',
  emptyMineTitle: 'No dashboards yet',
  emptyMineBody: 'Start from a copy of the Management Overview, or select ready widgets.',
  emptySharedTitle: 'Nothing shared with you yet',
  emptySharedBody: 'Dashboards that colleagues share with you appear here. The Management Overview is in the menu.',
  loadFailedTitle: 'Could not load the dashboards',
  loadFailedBody: 'Check your connection and try again.',
  count: (n: number) => `${n} ${n === 1 ? 'dashboard' : 'dashboards'}`,
  editable: 'You can edit',
  loading: 'Loading…',
  appsTitle: 'From your apps',
  appsBody: 'One dashboard for each connected app, with live data. It appears after the first import of the app.',
  appHint: 'Ready dashboard',
};

// Ready widgets of the add-widget and new-dashboard dialogs.
export const catalogStrings = {
  intro: 'Ready widgets from your connected apps. They show live data.',
  sources: { moco: 'MOCO', notion: 'Notion', hubspot: 'HubSpot', jira: 'Jira', asana: 'Asana', joined: 'Across apps' },
  add: 'Add',
  added: 'Added',
  addLabel: (title: string) => `Add ${title}`,
  // The visible word "Added" is part of the name (WCAG 2.5.3).
  addedLabel: (title: string) => `Added: ${title}`,
  addedStatus: (title: string) => `Added ${title}.`,
  done: 'Done',
  custom: 'Custom widget',
  back: 'Back to ready widgets',
  groupByLabel: 'Group by',
  groupByNone: 'No grouping',
  dimensions: {
    team: 'Team',
    person: 'Person',
    project: 'Project',
    stage: 'Stage',
    client: 'Client',
    status: 'Status',
  } as Record<string, string>,
};

// Rename, delete and remove actions of a dashboard of the user.
export const manageStrings = {
  more: 'More actions',
  rename: 'Rename',
  renameTitle: 'Rename this dashboard',
  renameConfirm: 'Save',
  renameFailed: 'Could not rename the dashboard. Try again.',
  delete: 'Delete',
  deleteTitle: 'Delete this dashboard?',
  deleteBody: (title: string) => `"${title}" and its widgets are deleted for you and for everyone you shared it with. You cannot restore it.`,
  deleteConfirm: 'Delete dashboard',
  deleteFailed: 'Could not delete the dashboard. Try again.',
  removeWidget: 'Remove widget',
  removeTitle: 'Remove this widget?',
  removeBody: (title: string) => `"${title}" leaves this dashboard. You can add it again later.`,
  removeConfirm: 'Remove widget',
  removeFailed: 'Could not remove the widget. Try again.',
};

// Drill-down panel copy (REQ-028).
export const drillStrings = {
  // `value` is the name of the bar or row that opened the panel; a KPI total has none.
  title: (widget: string, value?: string) => `Records: ${widget}${value ? ` \u00b7 ${value}` : ''}`,
  close: 'Close records panel',
  loading: 'Loading the records',
  emptyTitle: 'No records',
  emptyDescription: 'No records match this value and the filters.',
  errorTitle: 'Could not load the records',
  errorDescription: 'The query failed. Try again.',
  forbidden: 'Only Management users can open the records.',
  notPossible: 'Drill-down is not possible for this widget.',
  truncated: (limit: number) => `Showing the first ${limit} records. Narrow the filters to see the rest.`,
  clientLink: 'Open Client 360',
  // The records of a joined widget have one row for each app.
  appColumn: 'App',
  apps: { moco: 'MOCO', jira: 'Jira', asana: 'Asana' } as Record<string, string>,
  showRecords: (label: string) => `Show records for ${label}`,
  valuesLabel: 'Show the records of a value',
  openClient: (label: string) => `Open Client 360 for ${label}`,
};

// Preview of a proposal of the AI: the dashboard as it will be, before anything is saved (REQ-042).
export const previewStrings = {
  badge: 'Preview',
  bannerLabel: 'Preview',
  bannerTitle: 'This is a preview. Nothing is saved yet.',
  bannerNew: 'Apply creates this dashboard.',
  apply: 'Apply to dashboard',
  create: 'Create dashboard',
  discard: 'Discard',
  back: 'Back to chat',
  removedTitle: 'Apply removes these widgets',
  marks: { new: 'New', changed: 'Changed', moved: 'Moved' },
  applied: 'Applied. The dashboard has the changes.',
  discarded: 'Discarded. Nothing changed.',
  loading: 'Loading the preview',
  unavailableTitle: 'This preview is not available',
  unavailableText:
    'The proposal is closed, or the dashboard changed after the proposal. Go back to the chat and ask the AI for a new preview.',
  failed: 'The decision could not be saved. Try again.',
  closed:
    'This proposal can no longer be applied: the dashboard changed after the preview, or the proposal is closed. Go back to the chat and ask the AI for a new preview.',
};

// A widget on a query that the AI wrote (not an approved metric). The mark shows on every such widget.
export const aiQueryStrings = {
  mark: 'AI query, not an approved metric',
  short: 'AI query',
  showQuery: 'Show query',
  queryTitle: (title: string) => `Query of "${title}"`,
  queryText:
    'The AI wrote this query, and a user approved it. It is not an approved metric: check the figures before you use them. The query reads the data with your access. The filters of the dashboard do not change it.',
  queryTextNew:
    'The AI wrote this query. It is not an approved metric: check the figures before you use them. The query reads the data with your access. The filters of a dashboard do not change it.',
  truncated: (limit: number) => `The widget shows the first ${limit} rows of the query.`,
  close: 'Close',
};
