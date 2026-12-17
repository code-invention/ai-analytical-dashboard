import type { SourceId } from './api';

// What AIAD imports from a source that has nothing to choose (REQ-091, REQ-086, REQ-006).
const imports: Partial<Record<SourceId, string[]>> = {
  moco: ['Users', 'Absences', 'Time entries'],
  hubspot: ['Companies', 'Deals', 'Owners'],
};

// One plain sentence per documented status code of the list and save calls.
const failure = (what: string, name: string, status: number) => {
  if (status === 403) return 'Only an Admin can do this.';
  if (status === 409) return `AIAD has no working access to ${name}. Close this dialog and connect ${name} again.`;
  if (status === 502) return `AIAD could not read ${what} from ${name}. Try again.`;
  if (status === 503) return `${name} limits requests right now. Try again in a minute.`;
  return `AIAD could not load ${what}. Try again in a moment.`;
};

export const syncStrings = {
  importsHeading: (name: string) => `AIAD imports from ${name}`,
  imports: (source: SourceId) => imports[source] ?? [],
  nothingToChoose: 'There is nothing to choose.',
  loading: 'Loading the list…',
  databasesWhat: 'the databases',
  projectsWhat: 'the projects',
  listFailed: (what: string, name: string, status: number) => failure(what, name, status),
  tryAgain: 'Try again',
  // Notion
  databasesLegend: 'Projects databases',
  databasesHelp: 'Select one or more Notion databases that hold your projects.',
  inParent: (parent: string) => `in ${parent}`,
  search: 'Search by title',
  count: (shown: number, total: number) =>
    shown === total ? `${total} databases` : `${shown} of ${total} databases`,
  noMatch: 'No database has this title.',
  truncated: 'AIAD shows the first 500 databases. Search by title or paste a link.',
  emptyTitle: 'AIAD cannot see a database.',
  emptyBody: 'In Notion, share the projects database with the AIAD integration. Then select Refresh.',
  refresh: 'Refresh',
  linkLabel: 'Or paste a Notion link',
  linkHelp: 'Open the projects database in Notion and copy its link. AIAD adds it to your selection.',
  linkConfirmTitle: (title: string) => `Use the database "${title}"?`,
  linkConfirmBody: 'AIAD can read this database. Select "Use this database" to save it.',
  useDatabase: 'Use this database',
  changeLink: 'Change link',
  chooseOne: 'Select a database or paste a link.',
  tooManyDatabases: (max: number) => `Select at most ${max} databases.`,
  // The index reads every shared page, not only the projects database (REQ-005, REQ-057).
  pagesScope:
    'AIAD also reads every page that you share with the AIAD integration in Notion. To leave a page out, close this dialog and select "Pages to leave out" on the Notion card before you start the import.',
  linkFailed: (status: number) =>
    status === 403
      ? 'Only an Admin can do this.'
      : status === 409
        ? 'AIAD has no working access to Notion. Close this dialog and connect Notion again.'
        : status === 503
          ? 'Notion limits requests right now. Try again in a minute.'
          : 'AIAD could not check the link. Try again in a moment.',
  // Jira
  projectsLegend: 'Jira projects',
  projectsHelp: 'Select the projects that AIAD imports.',
  excludedReason: 'AIAD never imports this project.',
  selectOne: 'Select at least one project.',
  // Asana (REQ-098)
  workspacesWhat: 'the workspaces',
  workspaceLabel: 'Workspace',
  workspacePlaceholder: 'Select a workspace',
  selectWorkspace: 'Select a workspace.',
  noWorkspace: 'AIAD found no workspace for this access.',
  asanaProjectsLegend: 'Asana projects',
  asanaProjectsHelp: 'Select the projects that AIAD imports. AIAD imports the tasks of these projects.',
  noProject: 'AIAD found no project in this workspace.',
  selectAll: 'Select all',
  searchProjects: 'Search by name',
  projectCount: (shown: number, total: number) => (shown === total ? `${total} projects` : `${shown} of ${total} projects`),
  noProjectMatch: 'No project has this name.',
  removalAsana: (names: string[]) => `AIAD removes the projects ${names.join(', ')} and their tasks at the next reconciliation.`,
  removalWorkspace: 'AIAD removes the saved projects of the old workspace and their tasks at the next reconciliation.',
  // Save
  saveFailed: (status: number) =>
    status === 403
      ? 'Only an Admin can do this.'
      : status === 404
        ? 'AIAD cannot find this source. Close this dialog and check the card.'
        : status === 422
          ? 'AIAD cannot save this selection. Choose again.'
          : 'AIAD could not save the selection. Try again in a moment.',
  // Removal warning (REQ-091)
  removalTitle: 'AIAD removes data',
  removalProjects: (names: string[]) =>
    `AIAD removes the stored data of ${names.join(', ')} at the next reconciliation.`,
  // `unlisted`: the saved databases that the list does not hold any more, so they have no title.
  removalDatabases: (titles: string[], unlisted: number) =>
    titles.length
      ? `AIAD removes the projects of ${titles.join(', ')}${unlisted ? ` and of ${unlisted} more ${unlisted === 1 ? 'database' : 'databases'} that the list no longer shows` : ''} at the next reconciliation.`
      : 'AIAD removes the projects of a database that is no longer selected at the next reconciliation.',
  removalConfirm: 'Save and remove',
  keepEditing: 'Keep editing',
  // Step 4 (REQ-092)
  windowFailed: (status: number) =>
    status === 403 ? 'Only an Admin can do this.' : 'AIAD could not read the import time. Try again in a moment.',
  startsToday: (time: string) => `The first import starts today at ${time} (Europe/Berlin), after business hours.`,
  startsNow: 'The first import starts now.',
  alreadyScheduled: (time: string | null) =>
    time ? `The first import is already scheduled for ${time}.` : 'The first import is already scheduled.',
  alreadyRunning: 'The first import is already running.',
  alreadyDone: 'The first import already ran.',
  startNow: 'Start now',
  finish: 'Finish',
  startNowTitle: 'Start the import in business hours?',
  startNowBody: (name: string) =>
    `The import uses part of the request limit of ${name}. Other tools that use ${name} can become slower.`,
  startNowConfirm: 'Start import now',
  cancel: 'Cancel',
  starting: 'Starting the import…',
  importFailed: (status: number) =>
    status === 409
      ? 'AIAD cannot start the import now. Close this dialog and check the card.'
      : status === 422
        ? 'AIAD cannot start the import for this source. Close this dialog and check the card.'
        : status === 403
          ? 'Only an Admin can do this.'
          : 'AIAD could not start the import. Try again in a moment.',
  continueSetup: 'Continue setup',
  continueLabel: (name: string) => `Continue setup of ${name}`,
};
