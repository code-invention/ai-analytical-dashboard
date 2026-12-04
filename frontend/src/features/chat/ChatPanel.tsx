import { useRef, useState, type FormEvent, type KeyboardEvent } from 'react';
import { AnswerSources } from './AnswerSources';
import { ChatWidget } from './ChatWidget';
import { useCreateSession, useHistory, useSessions } from './api';
import { SessionList } from './SessionList';
import { chatStrings as s } from './strings';
import { useChatStream, type ChatMessage } from './useChatStream';

function Message({ message, busy }: { message: ChatMessage; busy: boolean }) {
  const mine = message.role === 'user';
  const step = message.steps[message.steps.length - 1];
  return (
    <li
      className={`rounded-lg border p-3 ${mine ? 'border-border-default bg-bg-subtle' : 'border-border-subtle bg-bg-surface'}`}
    >
      <p className="text-label text-text-secondary">{mine ? s.you : s.assistant}</p>
      {message.text && <p className="whitespace-pre-wrap text-body">{message.text}</p>}
      {busy && !message.text && !message.error && (
        <p className="text-body text-text-secondary">{step ? s.working(step) : s.sending}</p>
      )}
      {message.widgets.map((widget, i) => (
        <div key={i} className="mt-2">
          <ChatWidget spec={widget} />
        </div>
      ))}
      {message.sources !== undefined && <AnswerSources sources={message.sources} />}
      {message.error && (
        <p role="alert" className="mt-2 rounded-md border border-error-border bg-error-bg p-2 text-body text-error-fg">
          {message.error}
        </p>
      )}
    </li>
  );
}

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
  const [draft, setDraft] = useState('');
  const input = useRef<HTMLTextAreaElement>(null);

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    const text = draft.trim();
    if (!text || streaming) return;
    setDraft('');
    input.current?.focus();
    void send(text);
  };
  // Enter sends; Shift+Enter adds a new line.
  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      submit();
    }
  };

  return (
    <div className="flex min-w-0 flex-1 flex-col gap-4">
      <div role="log" aria-label={s.logLabel} aria-live="polite">
        <ol className="flex flex-col gap-3">
          {messages.map((message, i) => (
            <Message key={i} message={message} busy={streaming && i === messages.length - 1} />
          ))}
        </ol>
      </div>
      <form onSubmit={submit} className="flex flex-col gap-2">
        <label htmlFor="chat-input" className="text-label">
          {s.inputLabel}
        </label>
        <textarea
          id="chat-input"
          ref={input}
          rows={3}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={onKeyDown}
          className="rounded-md border border-border-control bg-bg-surface p-2 text-body"
        />
        <button
          type="submit"
          disabled={streaming || !draft.trim()}
          className="self-end rounded-md bg-action-primary px-3 py-2 text-label text-text-on-brand hover:bg-action-primary-hover disabled:bg-bg-muted disabled:text-text-disabled"
        >
          {s.send}
        </button>
      </form>
    </div>
  );
}

export function ChatPanel({ dashboardId }: { dashboardId?: string }) {
  const sessions = useSessions();
  const create = useCreateSession();
  const [activeId, setActiveId] = useState<string | null>(null);
  const history = useHistory(activeId);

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
      {create.isError && <p role="alert">{s.createFailed}</p>}
      {dashboardId && <p className="text-caption text-text-muted">{s.aboutDashboard}</p>}
      {activeId === null && <p className="text-body text-text-secondary">{s.pickSession}</p>}
      {activeId !== null && history.isError && <p role="alert">{s.historyFailed}</p>}
      {activeId !== null && history.data && (
        <Conversation key={activeId} sessionId={activeId} history={history.data} dashboardId={dashboardId} />
      )}
    </section>
  );
}
