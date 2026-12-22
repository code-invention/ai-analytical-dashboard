import { apiFetch } from '@/api/client';
import type { Connector, SourceId } from './api';

export interface Database {
  id: string;
  title: string;
  parentTitle: string | null;
}
export interface DatabaseList {
  databases: Database[];
  truncated: boolean;
}
export interface JiraProject {
  key: string;
  name: string;
  selected: boolean;
  selectable: boolean;
}
// A workspace or a project of Asana. The ID is a string of digits that the page never shows.
export interface AsanaItem {
  id: string;
  name: string;
}
export interface ImportWindow {
  insideBusinessHours: boolean;
  startsAt: string;
}
export type StartStep = 'sync' | 'import';

// MOCO and HubSpot have nothing to choose in step 3 (REQ-091).
export const hasSyncChoice = (source: SourceId) => source === 'teamos' || source === 'jira' || source === 'asana';

// Status 0 is a network failure. `message` is the plain text of a 422 from resolve-link.
export type Outcome<T> = { ok: true; data: T } | { ok: false; status: number; message?: string };

export async function call<T>(path: string, init?: RequestInit): Promise<Outcome<T>> {
  try {
    const response = await apiFetch(path, init);
    if (response.ok) return { ok: true, data: (await response.json().catch(() => ({}))) as T };
    const body = (await response.json().catch(() => ({}))) as { message?: string };
    return { ok: false, status: response.status, message: body.message };
  } catch {
    return { ok: false, status: 0 };
  }
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
});

const base = '/api/admin/connectors';

export const resolveLink = (url: string) =>
  call<{ id: string; title: string }>(`${base}/teamos/resolve-link`, json('POST', { url }));
export const importWindow = () => call<ImportWindow>(`${base}/first-import-window`);

// The server merges the keys; `enabled` turns the source on with its first selection.
export const saveSelection = (source: SourceId, selection: Record<string, unknown>) =>
  call<{ reconcileQueued: boolean }>(`${base}/${source}`, json('PUT', { enabled: true, ...selection }));

export const startImport = (source: SourceId, startNow: boolean) =>
  call<{ queued: boolean }>(`${base}/${source}/sync`, json('POST', startNow ? { kind: 'backfill', startNow } : { kind: 'backfill' }));

// The first open step of a source with access and no first import (REQ-089).
export function firstOpenStep(connector: Connector): StartStep {
  const { source, filters = {} } = connector;
  // Step 3 is the step that saves and enables: a source that is not enabled starts there.
  if (!connector.enabled) return 'sync';
  if (source === 'teamos' && !filters.projectsDatabaseId) return 'sync';
  if ((source === 'jira' || source === 'asana') && !(Array.isArray(filters.projects) && filters.projects.length)) return 'sync';
  return 'import';
}
