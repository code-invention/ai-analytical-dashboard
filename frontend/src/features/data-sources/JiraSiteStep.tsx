import { useEffect, useRef, useState, type RefObject } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError, apiFetch } from '@/api/client';
import { Button } from '@/components/ui/button';
import { connectorsKey, useConnectors } from './api';
import { connectStrings as t } from './connect-strings';
import { call } from './sync';
import { syncStrings as sync } from './sync-strings';

interface JiraSite {
  id: string;
  url: string;
  // False when the stored project selection belongs to another site. Only an explicit `false` removes
  // it: with no value the save sends the ID only, and the server refuses a removal that nobody confirmed.
  selectionKept?: boolean;
}

// A 409 carries a plain `detail` text that the Admin must read (no sign-in, or an ended access).
class SitesError extends ApiError {
  constructor(
    status: number,
    path: string,
    readonly detail?: string,
  ) {
    super(status, path);
  }
}

const path = '/api/admin/connectors/jira/sites';

async function loadSites(): Promise<JiraSite[]> {
  const response = await apiFetch(path);
  if (response.ok) return (await response.json()) as JiraSite[];
  const body = (await response.json().catch(() => ({}))) as { detail?: unknown };
  throw new SitesError(response.status, path, response.status === 409 && typeof body.detail === 'string' ? body.detail : undefined);
}

interface Props {
  tenantId: string;
  headingRef: RefObject<HTMLHeadingElement | null>;
  // The site is known and stored: the dialog shows its address and runs the access test (REQ-097).
  onResolved: (url: string) => void;
}

// Step 2 for Jira after a sign-in: the site of the access. One stored site goes on at once; else the Admin chooses (REQ-097).
export function JiraSiteStep({ tenantId, headingRef, onResolved }: Props) {
  const queryClient = useQueryClient();
  const sites = useQuery({ queryKey: ['admin', 'source-lists', tenantId, 'jira-sites'], queryFn: loadSites, retry: false, gcTime: 0 });
  const stored = useConnectors(tenantId).data?.find((c) => c.source === 'jira')?.filters?.cloudId;
  const list = sites.data ?? [];
  const known = typeof stored === 'string' ? list.find((x) => x.id === stored) : undefined;
  const choosing = sites.isSuccess && !known && list.length > 0;

  // The save also makes the site known: the dialog hears of it once.
  const resolved = useRef(false);
  // "Back" or a close during the save removes this step: the answer of the save must not go on to the test.
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);
  const resolve = (url: string) => {
    if (resolved.current || !mounted.current) return;
    resolved.current = true;
    onResolved(url);
  };
  useEffect(() => {
    if (known) resolve(known.url);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- runs when the stored site shows in the list
  }, [known]);

  // The choice is new content: the focus moves to the heading of the step (REQ-076).
  useEffect(() => {
    if (choosing) headingRef.current?.focus();
  }, [choosing, headingRef]);

  const [picked, setPicked] = useState<string>();
  const [message, setMessage] = useState<string>();
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string>();

  const save = async () => {
    const site = list.find((x) => x.id === picked);
    if (!site) return setMessage(t.siteSelect);
    setSaving(true);
    setError(undefined);
    // A site whose selection is not kept drops the stored projects: the server wants the removal confirmed.
    const body = site.selectionKept === false ? { cloudId: site.id, projects: [], confirmRemoval: true } : { cloudId: site.id };
    const outcome = await call('/api/admin/connectors/jira', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    if (!outcome.ok) {
      setSaving(false);
      setError(t.siteSaveFailed);
      return;
    }
    await queryClient.invalidateQueries({ queryKey: connectorsKey(tenantId) });
    resolve(site.url);
  };

  if (sites.isPending || known) {
    return (
      <p role="status" aria-busy="true" className="text-body text-text-secondary">
        {sync.loading}
      </p>
    );
  }
  if (sites.isError) {
    const detail = sites.error instanceof SitesError ? sites.error.detail : undefined;
    return (
      <div className="space-y-3">
        <p role="alert" className="text-body text-error-fg">
          {detail ?? sync.listFailed(t.sitesWhat, 'Jira', sites.error instanceof ApiError ? sites.error.status : 0)}
        </p>
        <Button variant="secondary" loading={sites.isFetching} onClick={() => void sites.refetch()}>
          {sync.tryAgain}
        </Button>
      </div>
    );
  }
  if (!list.length) {
    return <p className="text-body text-text-secondary">{t.siteNone}</p>;
  }
  return (
    <div className="space-y-4">
      <fieldset className="space-y-2" aria-describedby={message ? 'jira-site-message' : undefined}>
        <legend className="text-label text-text-primary">{t.siteLegend}</legend>
        <p className="text-caption text-text-secondary">{t.siteHelp}</p>
        {list.map((site) => (
          <div key={site.id}>
            <label className="flex min-h-6 items-start gap-2 text-body">
              <input
                type="radio"
                name="jira-site"
                className="mt-1"
                checked={picked === site.id}
                aria-describedby={site.selectionKept === false ? `jira-site-${site.id}-note` : undefined}
                onChange={() => {
                  setPicked(site.id);
                  setMessage(undefined);
                }}
              />
              {site.url}
            </label>
            {site.selectionKept === false && (
              <p id={`jira-site-${site.id}-note`} className="pl-6 text-caption text-text-secondary">
                {t.siteRestart}
              </p>
            )}
          </div>
        ))}
        {message && (
          <p id="jira-site-message" role="alert" className="text-caption text-error-fg">
            {message}
          </p>
        )}
      </fieldset>
      {error && (
        <p role="alert" className="text-body text-error-fg">
          {error}
        </p>
      )}
      <Button loading={saving} onClick={() => void save()}>
        {t.siteSave}
      </Button>
    </div>
  );
}
