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
      label: 'MOCO address',
      help: 'The address you use to sign in to MOCO.',
      example: 'Example: example.mocoapp.com',
    },
    secret: {
      label: 'API key',
      help: 'In MOCO, open Profile, then Integrations. Use an account API key with read-only access.',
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
  title: (source: string, step: string) => `Connect ${source}: ${step}`,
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
      ? 'Enter the address in this form: name.mocoapp.com.'
      : 'Enter the address in this form: name.atlassian.net.',
  badEmail: 'Enter a valid email address.',
  notionConnect: 'Connect with Notion',
  notionHelp: 'You sign in to Notion. You select only the pages that AIAD needs. AIAD reads them and changes nothing.',
  notionOff: 'Notion sign-in is not set up for this environment. Use an API key instead.',
  useKey: 'Use an API key instead',
  notionStoppedTitle: 'You stopped the Notion connection.',
  notionFailedTitle: 'The Notion connection did not work.',
  notionNothingSaved: 'AIAD saved nothing. Connect with Notion again, or use an API key.',
  notionPassed: 'Notion access stored. The access test passed.',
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
