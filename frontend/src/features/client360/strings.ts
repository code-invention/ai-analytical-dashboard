export const client360Strings = {
  loadFailed: 'Could not load this client. Reload the page to try again.',
  notFound: 'This client does not exist.',
  noLinkedRecord: 'No linked record',
  noLinkedRecordFor: (source: string) =>
    `${source} has no confirmed link for this client. Confirm a link on the mapping screen to see data here.`,
  linksTitle: 'Source records',
  noLinks: 'No source record is linked to this client yet.',
  hoursTitle: 'Hours per person (MOCO)',
  hoursTotal: 'Total hours',
  dealsTitle: 'Open deals (HubSpot)',
  deliveryTitle: 'Jira delivery health',
  teamosTitle: 'TeamOS client page',
  sources: { moco: 'MOCO', jira: 'Jira', teamos: 'TeamOS', hubspot: 'HubSpot' },
  openLink: (title: string) => `Open ${title} in TeamOS`,
};
