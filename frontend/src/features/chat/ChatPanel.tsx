import { useState } from 'react';
import { Composer } from './Composer';
import { MessageItem } from './MessageItem';
import { useCreateSession, useHistory, useSessions, type ChatSession } from './api';
import { SessionList } from './SessionList';
import { chatStrings as s } from './strings';
import { useChatStream, type ChatMessage } from './useChatStream';

function Conversation({
  sessionId,
  history,
  dashboardId,
}: {
  sessionId: string;
  history: ChatMessage[];
  dashboardId?: string;
}) {
  const { messages, streaming, send } = useChatStream(sessionId, history, dashboardId);

  return (
    <div className="flex min-w-0 flex-1 flex-col gap-6">
      <div role="log" aria-label={s.logLabel} aria-live="polite">
        <ol className="flex flex-col gap-6">
          {messages.map((message, i) => (
            <MessageItem key={i} message={message} busy={streaming && i === messages.length - 1} />
          ))}
        </ol>
      </div>
      <Composer streaming={streaming} showSuggestions={messages.length === 0} onSend={(text) => void send(text)} />
    </div>
  );
}

function Header({ session, dashboardId }: { session: ChatSession | undefined; dashboardId?: string }) {
  const started = session
    ? new Date(session.createdAt).toLocaleDateString('en-GB', {
        dateStyle: 'medium',
      })
    : '';
  return (
    <header className="flex flex-col gap-1 border-b border-border-default pb-3">
      <h2 className="text-heading-3">{session?.title || s.untitled}</h2>
      <p className="text-caption text-text-muted">
        {started && s.startedOn(started)}
        {started && dashboardId && ' · '}
        {dashboardId && s.aboutDashboard}
      </p>
    </header>
  );
}

export function ChatPanel({ dashboardId }: { dashboardId?: string }) {
  const sessions = useSessions();
  const create = useCreateSession();
  const [activeId, setActiveId] = useState<string | null>(null);
  const history = useHistory(activeId);
  const active = sessions.data?.find((session) => session.id === activeId);

  return (
    <section aria-labelledby="chat-title" className="flex gap-6">
      <h1 id="chat-title" className="sr-only">
        {s.title}
      </h1>
      {sessions.isError ? (
        <p role="alert">{s.sessionsFailed}</p>
      ) : (
        <SessionList
          sessions={sessions.data ?? []}
          activeId={activeId}
          onSelect={setActiveId}
          onNew={() =>
            create.mutate(undefined, {
              onSuccess: (session) => setActiveId(session.id),
            })
          }
        />
      )}
      <div className="flex min-w-0 flex-1 flex-col gap-4">
        {create.isError && <p role="alert">{s.createFailed}</p>}
        {activeId === null && <p className="text-body text-text-secondary">{s.pickSession}</p>}
        {activeId !== null && <Header session={active} dashboardId={dashboardId} />}
        {activeId !== null && history.isError && <p role="alert">{s.historyFailed}</p>}
        {activeId !== null && history.data && (
          <Conversation key={activeId} sessionId={activeId} history={history.data} dashboardId={dashboardId} />
        )}
      </div>
    </section>
  );
}
