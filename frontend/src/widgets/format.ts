import type { Cell } from './types';

// Columns of the query API that hold a share between 0 and 1: they read as a percentage.
const RATIO_COLUMNS = new Set(['overdue_share', 'sprint_completion', 'billable_ratio']);
// Columns of the query API that count something: they get thousands separators. A column of an uploaded
// file keeps its digits as they are, because a number there can be a year or a code.
const COUNT_COLUMNS = new Set([
  'hours',
  'deals',
  'open_deals',
  'won_deals',
  'lost_deals',
  'open_deal_value',
  'open_bugs',
  'open_tasks',
  'overdue_tasks',
  'completed_tasks',
  'absence_days',
  'projects',
  'amount',
  'hours_30d',
  'open_issues',
  'overdue_issues',
]);
// The column `source` of the records of a joined widget holds the key of an app.
const APP_NAMES: Record<string, string> = { moco: 'MOCO', jira: 'Jira', asana: 'Asana' };
// Dimensions that name a person, a team, a project or a client: the name gets its initials next to it.
const NAMED_COLUMNS = new Set(['person', 'team', 'project', 'client', 'person_name', 'project_name', 'owner_name', 'client_name']);

const count = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 });
const percent = new Intl.NumberFormat('en-US', { style: 'percent', maximumFractionDigits: 1 });

export const isRatio = (column: string | undefined) => RATIO_COLUMNS.has(column ?? '');
export const isNamed = (column: string | undefined) => NAMED_COLUMNS.has(column ?? '');

// The text of a table cell. The value itself does not change: sorting and the CSV export use the raw cell.
export function formatCell(column: string | undefined, cell: Cell): string | number {
  if (column === 'source' && typeof cell === 'string') return APP_NAMES[cell] ?? cell;
  if (typeof cell !== 'number') return cell ?? '';
  if (isRatio(column)) return percent.format(cell);
  return COUNT_COLUMNS.has(column ?? '') ? count.format(cell) : cell;
}
