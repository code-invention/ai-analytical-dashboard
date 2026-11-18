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
};

export const widgetStrings = {
  showAsTable: 'Show as table',
  showAsChart: 'Show as chart',
  loadingChart: 'Loading chart',
  noData: 'No data',
  target: 'Target',
  aboveTarget: 'Above target',
  belowTarget: 'Below target',
  atTarget: 'On target',
  chartLabel: (type: string, title: string) => `${type === 'line' ? 'Line' : 'Bar'} chart: ${title}`,
};
