const sourceNames: Record<string, string> = { notion: 'TeamOS', hubspot: 'HubSpot', jira: 'Jira', moco: 'MOCO' };

export const mappingStrings = {
  title: 'Map clients',
  meta: 'Confirm or reject the suggested links between source records and AIAD clients.',
  adminOnly: 'Only Admins can map clients.',
  adminOnlyBody: 'Ask an Admin of your workspace to open this page.',
  source: (key: string) => sourceNames[key] ?? key,
  loadFailedTitle: 'Could not load the link suggestions.',
  loadFailedBody: 'Check your connection and select Retry.',

  suggestionsTitle: 'Link suggestions',
  suggestionsCaption: 'Suggested links between source records and AIAD clients',
  suggestionsEmpty: 'No link suggestions',
  suggestionsEmptyBody: 'New suggestions appear here after the next sync.',
  columnSource: 'Source record',
  columnClient: 'AIAD client',
  columnConfidence: 'Confidence',
  columnReason: 'Reason',
  columnActions: 'Actions',
  confidence: (value: number) => `${Math.round(value * 100)}%`,
  confirm: 'Confirm',
  reject: 'Reject',
  confirmLabel: (record: string, client: string) => `Confirm link of ${record} to ${client}`,
  rejectLabel: (record: string, client: string) => `Reject link of ${record} to ${client}`,
  confirmed: (record: string, client: string) => `${record} is linked to ${client}.`,
  rejected: (record: string) => `The link for ${record} is rejected. AIAD does not suggest it again.`,

  gone: 'This suggestion does not exist anymore. The list is up to date now.',
  decided: 'Another Admin handled this suggestion already. The list is up to date now.',
  failed: 'The change failed. Try again.',
};
