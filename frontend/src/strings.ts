// All UI text is English (REQ-083). One place keeps the copy easy to review.
export const strings = {
  appName: 'AIAD',
  skipToContent: 'Skip to main content',
  navLabel: 'Main',
  navHome: 'Home',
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
