import type { SourceId } from './api';
import { dataSourcesStrings as s } from './strings';

const failure = (status: number) =>
  status === 403 ? 'Only an Admin can do this.' : status === 409 ? 'AIAD has no stored access for this source.' : 'AIAD could not do this. Try again in a moment.';

export const manageStrings = {
  title: (source: SourceId) => `Manage ${s.sourceName(source)}`,
  close: 'Close',
  lastSuccess: 'Last successful sync',
  runsHeading: 'Recent runs',
  runsCaption: (name: string) => `Recent sync runs of ${name}`,
  runsFailed: 'AIAD could not load the runs. Try again in a moment.',
  noRuns: 'No run yet.',
  colKind: 'Type',
  colStatus: 'Result',
  colStarted: 'Started',
  colWritten: 'Records saved',
  kind: (kind: string) => kind.charAt(0).toUpperCase() + kind.slice(1),
  runStatus: { running: 'Running', success: 'Succeeded', failed: 'Failed' },
  lastError: 'Last error',
  runFailedNoText: 'The last failed run has no message.',
  stoppedFailed: 'AIAD could not check for a stopped cleanup. Close this panel and open it again.',
  noError: 'No error.',
  testAgain: 'Test again',
  testing: 'Testing the access…',
  testPassed: 'The access works.',
  testFailed: (message: string) => `The access test failed. ${message}`,
  replace: 'Replace access',
  changeSync: 'Change what to sync',
  pause: 'Pause sync',
  resume: 'Resume sync',
  remove: 'Remove access',
  actionFailed: failure,
  removeTitle: 'Remove the access?',
  removeBody: 'AIAD stops the sync and deletes the stored access. The data that AIAD saved stays. Connect again to sync again.',
  removeConfirm: 'Remove access',
  removeCancel: 'Keep access',
  cleanupTitle: 'AIAD stopped a cleanup',
  cleanupBody: 'The source returned far fewer records than AIAD stores. AIAD stopped the cleanup to protect your data. If you confirm, AIAD removes these records:',
  cleanupConfirm: 'Confirm the cleanup',
  cleanupPaused: 'The sync is paused. Select "Resume sync" first. Then confirm the cleanup.',
  cleanupQueued: 'AIAD queued the cleanup.',
  cleanupFailed: (status: number) => (status === 409 ? 'AIAD cannot queue the cleanup now. A cleanup is already queued, or the sync is paused. Resume the sync if it is paused.' : failure(status)),
  // Jira: a saved project that the list no longer returns (REQ-091).
  keptHeading: 'Saved projects that AIAD cannot list',
  keptHelp: 'Jira does not return these projects now (archived or not readable). AIAD keeps their data unless you remove them.',
  removeProject: (key: string) => `Remove ${key}`,
};
