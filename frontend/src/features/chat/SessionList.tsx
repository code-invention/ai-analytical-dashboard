import type { ChatSession } from './api';
import { chatStrings as s } from './strings';

interface Props {
  sessions: ChatSession[];
  activeId: string | null;
  onSelect: (id: string) => void;
  onNew: () => void;
}

const DAY = 24 * 60 * 60 * 1000;

// Groups by created date (the session API returns no update time).
export function groupSessions(sessions: ChatSession[], now = new Date()) {
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const groups = [
    { label: s.groupToday, items: [] as ChatSession[] },
    { label: s.groupWeek, items: [] as ChatSession[] },
    { label: s.groupOlder, items: [] as ChatSession[] },
  ];
  for (const session of sessions) {
    const created = new Date(session.createdAt).getTime();
    const group = created >= startOfToday ? 0 : created >= startOfToday - 6 * DAY ? 1 : 2;
    groups[group]!.items.push(session);
  }
  return groups.filter((g) => g.items.length > 0);
}

export function SessionList({ sessions, activeId, onSelect, onNew }: Props) {
  return (
    <nav aria-label={s.sessionsLabel} className="flex w-70 shrink-0 flex-col gap-4">
      <button
        type="button"
        onClick={onNew}
        className="rounded-md bg-action-primary px-3 py-2 text-label text-text-on-brand hover:bg-action-primary-hover"
      >
        {s.newChat}
      </button>
      {sessions.length === 0 ? (
        <p className="text-body text-text-secondary">{s.noSessions}</p>
      ) : (
        groupSessions(sessions).map((group) => (
          <section key={group.label} aria-label={group.label} className="flex flex-col gap-1">
            <h2 className="px-2 font-mono text-overline uppercase text-text-muted">{group.label}</h2>
            <ul className="flex flex-col gap-1">
              {group.items.map((session) => (
                <li key={session.id}>
                  <button
                    type="button"
                    aria-current={session.id === activeId ? 'true' : undefined}
                    onClick={() => onSelect(session.id)}
                    className="w-full truncate rounded-md px-2 py-2 text-left text-body hover:bg-bg-subtle aria-[current=true]:bg-bg-brand-subtle aria-[current=true]:text-text-link"
                  >
                    {session.title || s.untitled}
                  </button>
                </li>
              ))}
            </ul>
          </section>
        ))
      )}
    </nav>
  );
}
