import type { SourceFreshness } from '@/api/freshness';
import type { DashboardWidget } from './api';

// Tech Lead rule (plan §13): Jira and HubSpot widgets show only when /api/freshness lists the connector.
// The same rule applies to Asana (AIAD-533) and to Notion (AIAD-534).
export const GATED_SOURCES = ['jira', 'hubspot', 'asana', 'notion'];

interface FreshnessResult {
  isPending: boolean;
  isError: boolean;
  data: SourceFreshness[] | undefined;
}

// While the call loads or has failed, a gated widget stays hidden.
// A widget that joins apps (AIAD-537) has two or more gated sources: it shows when one of them is listed.
export function hiddenByConnector(widget: Pick<DashboardWidget, 'sources'>, freshness: FreshnessResult): boolean {
  const gated = (widget.sources ?? []).filter((s) => GATED_SOURCES.includes(s));
  if (gated.length === 0) return false;
  if (freshness.isPending || freshness.isError || !Array.isArray(freshness.data)) return true;
  const listed = freshness.data;
  return gated.every((source) => !listed.some((f) => f.source === source));
}
