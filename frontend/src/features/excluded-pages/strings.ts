// The list has no page of its own: it opens from the Notion card of the Data sources page (Tech Lead 2026-12-16).
// No text shows a page ID or a page title: AIAD stores no title of an excluded page (REQ-077).
export const excludedStrings = {
  cardAction: (n?: number) => (n ? `Pages to leave out (${n})` : 'Pages to leave out'),
  title: 'Notion pages to leave out',
  intro:
    'AIAD reads every Notion page that you share with the AIAD integration. A page on this list stays out, with every page under it.',
  addLabel: 'Notion page link',
  addHint: 'In Notion, open the page and copy its link. Paste the link here.',
  add: 'Leave out',
  invalid: 'This is not a link to a Notion page. Copy the link in Notion and try again.',
  addFailed: 'AIAD could not add the page. Try again in a moment.',
  added: 'Page added. AIAD removes the data that it stored for the page at the next reconciliation.',
  alreadyListed: 'This page is already on the list.',
  loading: 'Loading the list…',
  tableCaption: 'Notion pages that stay out of AIAD',
  columnPage: 'Page',
  columnAdded: 'Left out since',
  columnActions: 'Actions',
  page: (n: number) => `Page ${n}`,
  open: 'Open in Notion',
  // The visible text comes first in the name (WCAG 2.5.3, label in name).
  openLabel: (n: number) => `Open in Notion: page ${n} (new tab)`,
  remove: 'Remove',
  removeLabel: (n: number) => `Remove page ${n} from the list`,
  confirmTitle: 'Remove this page from the list?',
  confirmBody: (n: number) =>
    `Page ${n} comes off the list. AIAD imports the page again, with everything under it, at the next sync.`,
  confirmRemove: 'Remove from the list',
  cancel: 'Keep on the list',
  removed: 'Page removed from the list. AIAD imports it again at the next sync.',
  removeFailed: 'AIAD could not remove the page. Try again in a moment.',
  empty: 'No page is left out.',
  loadFailed: 'AIAD could not load the list. Try again in a moment.',
  retry: 'Try again',
  close: 'Close',
};
