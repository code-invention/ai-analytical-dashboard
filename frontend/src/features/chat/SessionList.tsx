import type { ChatSession } from './api';
import { chatStrings as s } from './strings';

interface Props {
  sessions: ChatSession[];
  activeId: string | null;
  onSelect: (id: string) => void;
  onNew: () => void;
}

export function SessionList({ sessions, activeId, onSelect, onNew }: Props) {
  return (
    <nav aria-label={s.sessionsLabel} className="flex w-64 shrink-0 flex-col gap-2">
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
        <ul className="flex flex-col gap-1">
          {sessions.map((session) => (
            <li key={session.id}>
              <button
                type="button"
                aria-current={session.id === activeId ? 'true' : undefined}
                onClick={() => onSelect(session.id)}
                className="w-full truncate rounded-md border border-border-default px-3 py-2 text-left text-body hover:bg-bg-subtle aria-[current=true]:border-action-primary aria-[current=true]:bg-bg-brand-subtle"
              >
                {session.title || s.untitled}
              </button>
            </li>
          ))}
        </ul>
      )}
    </nav>
  );
}
