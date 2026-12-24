import { expect, it } from 'vitest';
import type { SourceFreshness } from '@/api/freshness';
import { hiddenByConnector } from './connectorRule';

const entry = (source: string): SourceFreshness => ({
  source,
  lastSuccessAt: null,
  status: 'ok',
  message: '',
});
const settled = (...sources: string[]) => ({
  isPending: false,
  isError: false,
  data: sources.map(entry),
});
const pending = { isPending: true, isError: false, data: undefined };
const failed = { isPending: false, isError: true, data: undefined };

it('[REQ-033] a Jira or HubSpot widget is hidden unless its connector is listed', () => {
  expect(hiddenByConnector({ sources: ['jira'] }, settled('moco'))).toBe(true);
  expect(hiddenByConnector({ sources: ['hubspot'] }, settled('moco', 'jira'))).toBe(true);
  expect(hiddenByConnector({ sources: ['jira'] }, settled('moco', 'jira'))).toBe(false);
  expect(hiddenByConnector({ sources: ['hubspot'] }, settled('hubspot'))).toBe(false);
});

it('[REQ-033] a Notion widget is hidden unless the Notion connector is listed', () => {
  expect(hiddenByConnector({ sources: ['notion'] }, settled('moco'))).toBe(true);
  expect(hiddenByConnector({ sources: ['notion'] }, settled('notion'))).toBe(false);
});

it('[REQ-033] an Asana widget is hidden unless the Asana connector is listed', () => {
  expect(hiddenByConnector({ sources: ['asana'] }, settled('moco', 'jira'))).toBe(true);
  expect(hiddenByConnector({ sources: ['asana'] }, pending)).toBe(true);
  expect(hiddenByConnector({ sources: ['asana'] }, settled('asana'))).toBe(false);
});

it('[REQ-033] a widget that joins apps shows when one of its gated connectors is listed', () => {
  const joined = { sources: ['moco', 'jira', 'asana'] };
  expect(hiddenByConnector(joined, settled('moco', 'jira'))).toBe(false);
  expect(hiddenByConnector(joined, settled('asana'))).toBe(false);
  // MOCO alone is not enough: the widget then has the hours and nothing to join them with.
  expect(hiddenByConnector(joined, settled('moco', 'hubspot'))).toBe(true);
  expect(hiddenByConnector(joined, pending)).toBe(true);
});

it('[REQ-033] a gated widget stays hidden while the freshness call loads, fails or returns no list', () => {
  expect(hiddenByConnector({ sources: ['jira'] }, pending)).toBe(true);
  expect(hiddenByConnector({ sources: ['hubspot'] }, failed)).toBe(true);
  expect(hiddenByConnector({ sources: ['jira'] }, { isPending: false, isError: false, data: undefined })).toBe(true);
});

it('[REQ-033] MOCO, dataset and old widgets are never hidden by the rule', () => {
  for (const freshness of [pending, failed, settled()]) {
    expect(hiddenByConnector({ sources: ['moco'] }, freshness)).toBe(false);
    expect(hiddenByConnector({ sources: [] }, freshness)).toBe(false);
    expect(hiddenByConnector({}, freshness)).toBe(false);
  }
});
