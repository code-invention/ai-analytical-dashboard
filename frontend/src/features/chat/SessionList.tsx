import { MessageSquare, Plus } from 'lucide-react';
import { Button } from '@/components/ui/button';
import type { ChatSession } from './api';
import { chatStrings as s } from './strings';

interface Props {
  sessions: ChatSession[];
  activeId: string | null;
  onSelect: (id: string) => void;
  onNew: () => void;
  failed?: boolean;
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

// The left pane of the chat panel (design: AI application, conversations).
export function SessionList({ sessions, activeId, onSelect, onNew, failed = false }: Props) {
  return (
    <nav
      aria-label={s.sessionsLabel}
      className="flex w-64 shrink-0 flex-col gap-3.5 border-r border-border-subtle bg-bg-subtle px-3 py-3.5"
    >
      <Button variant="secondary" className="w-full justify-start" onClick={onNew}>
        <Plus aria-hidden="true" className="size-4 text-text-muted" strokeWidth={1.75} />
        {s.newChat}
      </Button>
      {failed ? (
        <p role="alert" className="px-2 text-caption text-error-fg">
          {s.sessionsFailed}
        </p>
      ) : sessions.length === 0 ? (
        <p className="px-2 text-caption text-text-muted">{s.noSessions}</p>
      ) : (
        <div className="-mx-1 flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-1">
          {groupSessions(sessions).map((group) => (
            <section key={group.label} aria-label={group.label} className="flex flex-col">
              <h2 className="px-2 pb-1.5 font-mono text-overline uppercase text-text-muted">{group.label}</h2>
              <ul className="flex flex-col gap-0.5">
                {group.items.map((session) => (
                  <li key={session.id}>
                    <button
                      type="button"
                      aria-current={session.id === activeId ? 'true' : undefined}
                      title={session.title || undefined}
                      onClick={() => onSelect(session.id)}
                      className="group flex h-8.5 w-full items-center gap-2 rounded-md border border-transparent px-2 text-left text-label font-normal text-text-secondary hover:bg-bg-muted hover:text-text-primary aria-[current=true]:border-border-default aria-[current=true]:bg-bg-surface aria-[current=true]:font-medium aria-[current=true]:text-text-primary aria-[current=true]:shadow-xs"
                    >
                      <MessageSquare
                        aria-hidden="true"
                        className="size-3.5 shrink-0 text-text-muted group-aria-[current=true]:text-action-primary"
                        strokeWidth={1.75}
                      />
                      <span className="truncate">{session.title || s.untitled}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      )}
    </nav>
  );
}
