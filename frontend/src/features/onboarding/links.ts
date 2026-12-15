import type { ItemKey } from './api';

// The screen maps each checklist key to its own route. It never follows the href that the API sends.
export type ItemLink =
  | { to: '/admin/data-sources' }
  | { to: '/admin/excluded-pages' }
  | { to: '/admin/data-sources/$source/review-clients'; params: { source: 'teamos' } };

export const itemLink: Record<ItemKey, ItemLink | null> = {
  contact: null,
  sources: null,
  entraGroups: null,
  excludedPages: { to: '/admin/excluded-pages' },
  connectSources: { to: '/admin/data-sources' },
  firstImport: { to: '/admin/data-sources' },
  reviewClients: { to: '/admin/data-sources/$source/review-clients', params: { source: 'teamos' } },
  standardDashboards: { to: '/admin/data-sources' },
};
