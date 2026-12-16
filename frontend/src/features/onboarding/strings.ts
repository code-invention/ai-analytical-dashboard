import type { ItemKey, PlannedSource } from './api';
import type { ItemLink } from './links';

export const onboardingStrings = {
  title: 'Onboarding',
  // The subtitle follows the status: a live workspace already holds real data.
  metaOnboarding: 'Finish the setup items before you connect a source.',
  metaLive: 'The setup state of your workspace and the progress of your data.',
  statusOnboardingTitle: 'Setup is not complete.',
  statusOnboardingBody: 'You cannot connect a source until the four setup items are done.',
  statusLiveTitle: 'Setup is complete.',
  statusLiveBody: 'Your workspace is live.',
  statusLiveOpenTitle: 'Your workspace is live, and some setup items are open.',
  statusLiveOpenBody: 'You cannot connect a new source until they are done. Existing connections stay.',
  statusFinishTitle: 'All setup items are done.',
  statusFinishBody: 'Select Finish setup to go live.',
  finish: 'Finish setup',
  finished: 'Setup is complete. Your workspace is live.',
  finishFailed: 'Could not finish setup. Try again.',
  setupHeading: 'Setup items',
  setupHint: 'You can connect a source only when these four items are done.',
  stepsHeading: 'Data steps',
  stepsHint: 'These steps show your progress. They never block a connection.',
  progress: (done: number, total: number) => `${done} of ${total} done`,
  progressLabel: (heading: string) => `${heading}: progress`,
  done: 'Done',
  open: 'Open',
  items: {
    contact: { title: 'Name a contact', hint: 'The person that the delivery team contacts about this workspace. The app sends no email to this address.' },
    sources: { title: 'Choose the sources', hint: 'Select each source that you plan to connect. This is a plan only: you can connect other sources later.' },
    entraGroups: { title: 'Map the Entra groups', hint: 'The delivery team maps one group for Admins and one for Management. You cannot do this step in the app.' },
    excludedPages: { title: 'Review the excluded pages', hint: 'Open the list of excluded pages and check it. Then confirm the review here.' },
    connectSources: { title: 'Connect the sources', hint: 'Connect each source on the Data sources page.' },
    firstImport: { title: 'Run the first import', hint: 'Start the first import on the Data sources page.' },
    reviewClients: { title: 'Review clients', hint: 'Choose the records that become clients.' },
    standardDashboards: { title: 'Standard dashboard', hint: 'The app creates the standard dashboard after the first import.' },
  } satisfies Record<ItemKey, { title: string; hint: string }>,
  // The link text names the page it opens. It does not repeat the title of the item.
  linkText: { '/admin/data-sources': 'Open Data sources', '/admin/excluded-pages': 'Open the excluded pages' } satisfies Record<ItemLink['to'], string>,
  // Several data steps link to the same page: the accessible name adds the step.
  goTo: (linkText: string, title: string) => `${linkText}: ${title}`,
  contactName: 'Contact name',
  contactEmail: 'Contact email',
  emailInvalid: 'Enter a valid email address, for example name@example.com.',
  sourcesLegend: 'Planned sources',
  sourceNames: { moco: 'MOCO', jira: 'Jira', teamos: 'TeamOS', hubspot: 'HubSpot', claude: 'Claude', github: 'GitHub' } satisfies Record<PlannedSource, string>,
  reviewed: 'I reviewed the excluded pages.',
  save: 'Save',
  saved: 'Saved.',
  savedLive: 'Saved. Setup is complete and your workspace is live.',
  saveFailed: 'Could not save. Try again.',
  saveRejected: 'The app could not accept these values. Check them and try again.',
  loadFailedTitle: 'Could not load the checklist.',
  loadFailedBody: 'Check your connection and try again.',
  retry: 'Try again',
};

// Shown on the Data sources page while a setup item is open (REQ-088).
export const blockStrings = {
  title: 'Connecting is not available yet.',
  body: (titles: string[]) => `Finish these setup items first: ${titles.join(', ')}.`,
  link: 'Open the onboarding checklist',
  finishBody: 'All setup items are done. Open the onboarding checklist and select Finish setup.',
};
