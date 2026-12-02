// All UI text is English (REQ-083). One place keeps the copy easy to review.
export const strings = {
  appName: 'AIAD',
  skipToContent: 'Skip to main content',
  navLabel: 'Main',
  navHome: 'Home',
  navDashboards: 'Dashboards',
  navMetrics: 'Metrics',
  navChat: 'Chat',
  homeTitle: 'Welcome to AIAD',
  homeIntro: 'Your analytical dashboards will appear here.',
  dbChecking: 'Checking database',
  dbOk: 'db ok',
  dbDown: 'db down',
  loading: 'Loading',
  noAccessTitle: 'No access',
  noAccessBody: 'Your account is in no AIAD group. Ask IT Operations to add you, then sign in again.',
  tenantLabel: 'Tenant',
  tenantSwitchFailed: 'Could not switch the tenant.',
  signOut: 'Sign out',
  signOutFailed: 'Could not sign out. Try again.',
  loadFailed: 'Could not load your account. Reload the page to try again.',
  signIn: 'Sign in again',
  freshnessLabel: 'Data freshness',
  freshnessNever: 'never synced',
  freshnessWarning: 'Warning',
  freshnessLoadFailed: 'Could not load the sync status.',
};

export const widgetStrings = {
  showAsTable: 'Show as table',
  loadingChart: 'Loading chart',
  noData: 'No data',
  target: 'Target',
  aboveTarget: 'Above target',
  belowTarget: 'Below target',
  atTarget: 'On target',
  chartLabel: (type: string, title: string) => `${type === 'line' ? 'Line' : 'Bar'} chart: ${title}`,
};

export const metricLabel = (key: string) => {
  const text = key.replace(/_/g, ' ');
  return text.charAt(0).toUpperCase() + text.slice(1);
};

export const metricStrings = {
  title: 'Metrics',
  listLabel: 'Metrics',
  selectPrompt: 'Select a metric to read its definition.',
  loading: 'Loading',
  loadFailed: 'Could not load the metrics. Reload the page to try again.',
  forbidden: 'Your role does not allow this action.',
  conflict: 'The definition changed in the meantime. Reload the page and try again.',
  actionFailed: 'The action failed. Try again.',
  definition: 'Definition',
  noDefinition: 'No definition yet',
  version: 'Version',
  status: 'Status',
  approved: 'approved',
  draft: 'draft',
  approver: 'Approved by',
  approvalDate: 'Approval date',
  none: 'None',
  unknownApprover: 'Unknown user',
  pendingDraftTitle: (version: number) => `Pending draft, version ${version}`,
  approve: 'Approve',
  newDraftLabel: 'New draft definition',
  createDraft: 'Create draft',
};

export const gridStrings = {
  gridLabel: 'Dashboard widgets',
  controlsLabel: (title: string) => `Layout controls for ${title}`,
  moveUp: 'Move up',
  moveDown: 'Move down',
  moveLeft: 'Move left',
  moveRight: 'Move right',
  wider: 'Make wider',
  narrower: 'Make narrower',
  taller: 'Make taller',
  shorter: 'Make shorter',
  placed: (title: string, x: number, y: number, w: number, h: number) =>
    `${title} is at column ${x + 1}, row ${y + 1}, ${w} wide, ${h} high.`,
  saved: 'Layout saved.',
  saveFailed: 'Could not save the layout. Try again.',
  empty: 'This dashboard has no widgets yet.',
};
