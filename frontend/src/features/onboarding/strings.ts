import type { ItemKey, PlannedSource } from './api';

export const onboardingStrings = {
  title: 'Onboarding',
  meta: 'Finish these steps before you connect real data.',
  statusOnboarding: 'Setup is not complete. AIAD blocks real connections until the four setup items are done.',
  statusLive: 'Setup is complete. Your workspace is live.',
  statusLiveOpen: 'Your workspace is live. Some setup items are still open. Finish them to unblock new connections.',
  setupHeading: 'Setup items',
  stepsHeading: 'Data steps',
  stepsHint: 'These steps show your progress. They never block a connection.',
  done: 'Done',
  open: 'Open',
  items: {
    contact: { title: 'Name a contact', hint: 'Add the name and the email address of the person that AIAD contacts.' },
    sources: { title: 'Choose the sources', hint: 'Select at least one source that you plan to connect.' },
    entraGroups: { title: 'Map the Entra groups', hint: 'The delivery team maps one group for Admins and one for Management. Ask them if this item is open.' },
    excludedPages: { title: 'Review the excluded pages', hint: 'Check the list of excluded pages, then confirm the review below.' },
    connectSources: { title: 'Connect the sources', hint: 'Connect each source on the Data sources page.' },
    firstImport: { title: 'Run the first import', hint: 'Start the first import on the Data sources page.' },
    reviewClients: { title: 'Review clients', hint: 'Choose the records that AIAD turns into clients.' },
    standardDashboards: { title: 'Standard dashboards', hint: 'AIAD creates the standard dashboards after the first import.' },
  } satisfies Record<ItemKey, { title: string; hint: string }>,
  goTo: (title: string) => `Go to: ${title}`,
  formHeading: 'Your details',
  contactName: 'Contact name',
  contactEmail: 'Contact email',
  emailInvalid: 'Enter a valid email address, for example name@example.com.',
  sourcesLegend: 'Planned sources',
  sourcesHint: 'Select every source you plan to connect.',
  sourceNames: { moco: 'MOCO', jira: 'Jira', teamos: 'TeamOS', hubspot: 'HubSpot', claude: 'Claude', github: 'GitHub' } satisfies Record<PlannedSource, string>,
  reviewed: 'I reviewed the excluded pages.',
  save: 'Save',
  saved: 'Saved.',
  savedLive: 'Saved. Setup is complete and your workspace is live.',
  saveFailed: 'Could not save. Try again.',
  saveRejected: 'AIAD could not accept these values. Check them and try again.',
  loadFailedTitle: 'Could not load the checklist.',
  loadFailedBody: 'Check your connection and try again.',
  retry: 'Try again',
};

// Shown on the Data sources page while a setup item is open (REQ-088).
export const blockStrings = {
  title: 'Connecting is not available yet.',
  body: (titles: string[]) => `Finish these setup items first: ${titles.join(', ')}.`,
  link: 'Open the onboarding checklist',
};
