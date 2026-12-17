import { apiFetch } from '@/api/client';
import type { Connector, SourceId } from './api';

export type FieldName = 'baseUrl' | 'account' | 'secret';
export type FormValues = Record<FieldName, string>;
export type FieldErrors = Partial<Record<FieldName, string>>;

export type FailureClass =
  | 'access_rejected'
  | 'permission_missing'
  | 'address_not_found'
  | 'rate_limited'
  | 'unreachable'
  | 'timeout'
  | 'not_a_database';

export interface AccessTestResult {
  ok: boolean;
  failureClass: FailureClass | null;
  entity: string | null;
  message: string;
  readable: string[];
  // Only after a key replaced a sign-in access whose end the provider did not confirm (REQ-095).
  warning?: string;
}

export type ConnectOutcome =
  { kind: 'result'; result: AccessTestResult } | { kind: 'invalid'; errors: FieldErrors } | { kind: 'failed' };

// Fields per source (requirements table "Access and choices per source").
export const SOURCE_FIELDS: Record<SourceId, FieldName[]> = {
  moco: ['baseUrl', 'secret'],
  teamos: ['secret'],
  jira: ['baseUrl', 'account', 'secret'],
  asana: ['secret'],
  hubspot: ['secret'],
};

// The provider of the sign-in for each source (REQ-096, REQ-097). MOCO has no sign-in (REQ-100).
export const SIGN_IN_PROVIDER: Partial<Record<SourceId, string>> = { teamos: 'Notion', jira: 'Jira', asana: 'Asana', hubspot: 'HubSpot' };

// Notion always shows the sign-in button, disabled without the settings (REQ-096).
// Another source shows it only when the server offers the sign-in (REQ-097).
export function signInShown(source: SourceId, oauthAvailable: boolean | undefined): boolean {
  return SIGN_IN_PROVIDER[source] !== undefined && (source === 'teamos' || oauthAvailable === true);
}

// A Jira sign-in with no stored site: the access covers two or more sites and the Admin made no choice yet (REQ-097).
export function siteMissing(connector: Connector | undefined): boolean {
  return connector?.source === 'jira' && connector.accessKind === 'oauth' && typeof connector.filters?.cloudId !== 'string';
}

// One DNS label: 1 to 63 characters, no hyphen at the start or the end.
const MOCO_HOST = /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.mocoapp\.com$/i;
const HOSTS: Partial<Record<SourceId, RegExp>> = {
  jira: /^[a-z0-9][a-z0-9-]*\.atlassian\.net$/i,
};

// MOCO step 1 asks for the account name only; the page builds the address (REQ-100).
export const MOCO_SUFFIX = '.mocoapp.com';

// A pasted full address, with or without https://, a port, a path, a query or a fragment, becomes the account name.
export const mocoAccountName = (value: string): string =>
  value
    .trim()
    .replace(/^https?:\/\//i, '')
    .replace(/[/?#:].*$/, '')
    .replace(/\.mocoapp\.com$/i, '');

// The address AIAD sends for an account name, or null when the name has the wrong form.
export function mocoAddress(value: string): string | null {
  const host = `${mocoAccountName(value)}${MOCO_SUFFIX}`;
  return MOCO_HOST.test(host) ? host : null;
}
// The longest value the server takes (ConnectBody max_length).
export const MAX_LENGTH: Record<FieldName, number> = {
  secret: 4096,
  baseUrl: 2048,
  account: 256,
};
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

// Returns the message key per field; the dialog maps a key to its text.
export function validate(source: SourceId, values: FormValues): Partial<Record<FieldName, 'required' | 'form'>> {
  const errors: Partial<Record<FieldName, 'required' | 'form'>> = {};
  for (const field of SOURCE_FIELDS[source]) {
    const value = values[field].trim();
    // The server accepts a pasted https:// address with a trailing slash.
    const host = value.replace(/^https:\/\//i, '').replace(/\/$/, '');
    if (!value) errors[field] = 'required';
    else if (field === 'baseUrl' && !(source === 'moco' ? mocoAddress(value) : HOSTS[source]?.test(host))) errors[field] = 'form';
    else if (field === 'account' && !EMAIL.test(value)) errors[field] = 'form';
  }
  return errors;
}

// The secret goes in this one request. It is not kept in the query cache or in any storage.
export async function connectSource(source: SourceId, values: FormValues): Promise<ConnectOutcome> {
  const body: Partial<FormValues> = { secret: values.secret };
  if (SOURCE_FIELDS[source].includes('baseUrl')) {
    body.baseUrl = (source === 'moco' && mocoAddress(values.baseUrl)) || values.baseUrl.trim();
  }
  if (SOURCE_FIELDS[source].includes('account')) body.account = values.account.trim();
  try {
    const response = await apiFetch(`/api/admin/connectors/${source}/connect`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    if (response.status === 422) {
      const { errors } = (await response.json()) as {
        errors?: { field: FieldName; message: string }[];
      };
      const byField: FieldErrors = {};
      for (const e of errors ?? []) if (SOURCE_FIELDS[source].includes(e.field)) byField[e.field] = e.message;
      // An error with no field of ours (for example a value over max_length) is a plain failure.
      if (!Object.keys(byField).length) return { kind: 'failed' };
      return { kind: 'invalid', errors: byField };
    }
    if (!response.ok) return { kind: 'failed' };
    return {
      kind: 'result',
      result: (await response.json()) as AccessTestResult,
    };
  } catch {
    return { kind: 'failed' };
  }
}
