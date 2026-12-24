const sourceNames: Record<string, string> = { moco: 'MOCO', hubspot: 'HubSpot', jira: 'Jira', asana: 'Asana', teamos: 'Notion', notion: 'Notion', apps: 'MOCO, Jira, Asana' };

export const metricCatalogStrings = {
  count: (total: number) => `${total} ${total === 1 ? 'metric' : 'metrics'}`,
  intro: 'How the application calculates each number that it shows.',
  colMetric: 'Metric',
  colSource: 'Source',
  colDefinition: 'Definition',
  source: (key: string) => sourceNames[key] ?? key,
  empty: 'There are no metrics.',
};
