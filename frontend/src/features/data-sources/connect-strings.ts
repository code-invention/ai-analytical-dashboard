import type { FieldName } from './connect';
import type { SourceId } from './api';

interface FieldText {
  label: string;
  help: string;
  example: string;
}

// Help text says where the value is in the source app. Examples are synthetic.
const fields: Record<SourceId, Partial<Record<FieldName, FieldText>>> = {
  moco: {
    baseUrl: {
      label: 'Account name',
      help: 'The first part of the address you use to sign in to MOCO.',
      example: 'Example: example',
    },
    secret: {
      label: 'API key',
      help: 'Use a key with read-only access.',
      example: 'Paste the key. AIAD hides it.',
    },
  },
  teamos: {
    secret: {
      label: 'Integration secret',
      help: 'In Notion, open Settings, then Connections. Use the secret of an internal integration with read access only.',
      example: 'Paste the secret. AIAD hides it.',
    },
  },
  jira: {
    baseUrl: {
      label: 'Jira site address',
      help: 'The address you use to sign in to Jira.',
      example: 'Example: example.atlassian.net',
    },
    account: {
      label: 'Service user email',
      help: 'The email of the AIAD service user in Jira. Do not use a personal account.',
      example: 'Example: aiad@example.com',
    },
    secret: {
      label: 'API token',
      help: 'In Atlassian, open Security, then API tokens. Create the token for the AIAD service user.',
      example: 'Paste the token. AIAD hides it.',
    },
  },
  asana: {
    secret: {
      label: 'Personal access token',
      help: 'Create the token in the developer console of Asana. Use the AIAD service user. The token has all the rights of its user. "Connect with Asana" is the better way when it is available.',
      example: 'Paste the token. AIAD hides it.',
    },
  },
  hubspot: {
    secret: {
      label: 'Access token',
      help: 'In HubSpot, open your private app. Use the AIAD service user. The app needs read scopes only.',
      example: 'Paste the token. AIAD hides it.',
    },
  },
};

export const connectStrings = {
  field: (source: SourceId, name: FieldName): FieldText => fields[source][name] as FieldText,
  title: (source: string) => `Connect ${source}`,
  titleWithStep: (source: string, step: string) => `Connect ${source}: ${step}`,
  steps: ['Access', 'Test', 'Choose what to sync', 'First import'],
  next: 'Next',
  cancel: 'Cancel',
  close: 'Close',
  back: 'Back',
  testAgain: 'Test again',
  show: 'Show',
  showField: (label: string) => `Show ${label}`,
  required: (label: string) => `Enter the ${label.toLowerCase()}.`,
  badAddress: (source: SourceId) =>
    source === 'moco'
      ? 'Enter the account name only. Use letters, numbers and hyphens.'
      : 'Enter the address in this form: name.atlassian.net.',
  badEmail: 'Enter a valid email address.',
  // MOCO has no sign-in for other apps: three steps show where the key is (REQ-100).
  mocoStepsTitle: 'How to get the API key',
  mocoSteps: [
    'Open "Settings > Extensions > API & Webhooks" in MOCO.',
    'Create an account API key with read-only access.',
    'Paste the key in the field below.',
  ],
  openMoco: 'Open MOCO',
  openMocoLabel: 'Open MOCO (new tab)',
  openMocoHelp: 'MOCO opens in a new tab.',
  openMocoOff: 'Enter the account name first.',
  signInConnect: (provider: string) => `Connect with ${provider}`,
  // Notion keeps its text (REQ-096). Each other source says which account signs in (decision D2, REQ-097).
  signInHelp: (source: SourceId) =>
    source === 'teamos'
      ? 'You sign in to Notion. You select only the pages that AIAD needs. AIAD reads them and changes nothing.'
      : 'Sign in with the AIAD service user if your company has one. If not, use an admin account that stays in the company.',
  // Jira only: the Atlassian approval page warns about an app that Atlassian did not review.
  signInNote: (source: SourceId) =>
    source === 'jira' ? 'The Atlassian approval page says that Atlassian did not review the app. This is normal for an app of one company.' : undefined,
  signInOff: (provider: string) => `${provider} sign-in is not set up for this environment. Use an API key instead.`,
  useKey: 'Use an API key instead',
  signInStoppedTitle: (provider: string) => `You stopped the ${provider} connection.`,
  signInFailedTitle: (provider: string) => `The ${provider} connection did not work.`,
  signInNothingSaved: (provider: string) => `AIAD saved nothing. Connect with ${provider} again, or use an API key.`,
  // The access that the new one replaced did not end at the provider: the revoke failed, or AIAD has no call that
  // ends it (REQ-095, ADR-009 items 8 and 10). One text for both cases. AIAD cannot tell if the new sign-in used
  // the same account, and for the same account the provider lists one connection only: the text names the case.
  oldGrantTitle: 'The old connection can still be active.',
  oldGrantLeft: (provider: string) =>
    `AIAD saved the new access. ${provider} can still list the old AIAD connection. If the old connection was for another account, remove it in the settings of ${provider}.`,
  // Jira site of a sign-in access (REQ-097).
  siteShown: (url: string) => `Jira site: ${url}`,
  siteLegend: 'Jira site',
  siteHelp: 'Select the site that AIAD reads.',
  siteRestart: 'AIAD starts the project selection again for this site.',
  siteSelect: 'Select a Jira site.',
  siteSave: 'Use this site',
  siteSaveFailed: 'AIAD could not save the site. Try again.',
  siteNone: 'This Atlassian account has no Jira site. Go back and sign in with an account that has one.',
  sitesWhat: 'the sites',
  testing: 'Testing the access…',
  passed: 'The access works. AIAD stored it.',
  canRead: (names: string[]) => `AIAD can read: ${names.join(', ')}.`,
  failedTitle: 'The test did not pass.',
  testUnavailable: 'AIAD could not run the test. Try again in a moment.',
  discardTitle: 'Close without saving?',
  discardBody: 'AIAD keeps nothing until the test passes. The values you typed are lost.',
  keepEditing: 'Keep editing',
  discard: 'Close and discard',
};
