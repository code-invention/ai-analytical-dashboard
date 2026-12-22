import { Sparkles } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Alert } from '@/components/ui/alert';
import { Skeleton } from '@/components/ui/skeleton';
import { cn } from '@/lib/utils';
import { Composer } from './Composer';
import { MessageItem } from './MessageItem';
import { useCreateSession, useHistory, useSessions, type ChatSession } from './api';
import { SessionList } from './SessionList';
import { chatStrings as s } from './strings';
import { useChatStream, type ChatMessage } from './useChatStream';

const NO_HISTORY: ChatMessage[] = [];

function Welcome() {
  return (
    <div className="relative flex min-h-0 flex-1 flex-col items-center justify-center gap-3 overflow-y-auto px-10 py-6 text-center">
      {/* A quiet dot pattern behind the greeting; it fades out toward the composer. */}
      <span aria-hidden="true" className="pointer-events-none absolute inset-0 bg-dot-grid mask-fade-b" />
      <span aria-hidden="true" className="relative flex size-16 items-center justify-center">
        <span className="absolute inset-0 rounded-full border border-border-subtle" />
        <span className="absolute inset-2 rounded-full border border-border-default" />
        <span className="relative flex size-11 items-center justify-center rounded-lg bg-brand-tile text-text-on-brand shadow-brand">
          <Sparkles className="size-5" strokeWidth={1.75} />
        </span>
      </span>
      <h3 className="relative mt-2 text-title text-text-primary">{s.welcomeTitle}</h3>
      <p className="relative max-w-md text-body text-text-secondary">{s.welcomeText}</p>
    </div>
  );
}

function Conversation({
  sessionId,
  history,
  dashboardId,
  start,
}: {
  sessionId: string | null;
  history: ChatMessage[];
  dashboardId?: string;
  start: (text: string) => Promise<string>;
}) {
  const { messages, streaming, send } = useChatStream(sessionId, history, dashboardId, start);
  const log = useRef<HTMLDivElement>(null);
  // The latest message stays in view until the user scrolls up to read an earlier one.
  const pinned = useRef(true);

  useEffect(() => {
    const box = log.current;
    const content = box?.firstElementChild;
    if (!box || !content || typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(() => {
      if (pinned.current) box.scrollTop = box.scrollHeight;
    });
    observer.observe(content);
    return () => observer.disconnect();
  }, []);

  const empty = messages.length === 0;
  return (
    <>
      {empty && <Welcome />}
      <div
        ref={log}
        role="log"
        aria-label={s.logLabel}
        aria-live="polite"
        // A scroll area without a control inside must take the keyboard focus (WCAG 2.1.1).
        tabIndex={empty ? undefined : 0}
        onScroll={(event) => {
          const box = event.currentTarget;
          pinned.current = box.scrollHeight - box.scrollTop - box.clientHeight < 48;
        }}
        className={cn(empty ? 'sr-only' : 'min-h-0 flex-1 overflow-y-auto px-10 py-6')}
      >
        <ol className="mx-auto flex w-full max-w-4xl flex-col gap-7">
          {messages.map((message, i) => (
            <MessageItem
              key={i}
              message={message}
              busy={streaming && i === messages.length - 1}
              superseded={i < messages.length - 1}
            />
          ))}
        </ol>
      </div>
      <div className="mx-auto w-full max-w-4xl shrink-0 px-10 pb-5">
        <Composer
          streaming={streaming}
          showSuggestions={empty}
          onSend={(text) => {
            pinned.current = true;
            void send(text);
          }}
        />
      </div>
    </>
  );
}

function Header({ title, session, dashboardId }: { title: string; session?: ChatSession; dashboardId?: string }) {
  const started = session ? new Date(session.createdAt).toLocaleDateString('en-GB', { dateStyle: 'medium' }) : '';
  return (
    <header className="flex h-13 shrink-0 items-center justify-between gap-4 border-b border-border-subtle px-6">
      <h2 className="truncate text-subhead text-text-primary">{title}</h2>
      {(started || dashboardId) && (
        <p className="shrink-0 text-caption text-text-muted">
          {started && s.startedOn(started)}
          {started && dashboardId && ' · '}
          {dashboardId && s.aboutDashboard}
        </p>
      )}
    </header>
  );
}

function HistoryLoading() {
  return (
    <div aria-busy="true" className="mx-auto flex min-h-0 w-full max-w-4xl flex-1 flex-col gap-4 px-10 py-6">
      <span className="sr-only">{s.historyLoading}</span>
      <Skeleton className="ml-auto h-10 w-1/3" />
      <Skeleton className="h-5 w-2/3" />
      <Skeleton className="h-5 w-1/2" />
    </div>
  );
}

// `key` names the open conversation: a conversation that the user starts here keeps its key when the
// server gives it an ID, so its messages stay on screen.
interface Open {
  key: string;
  sessionId: string | null;
  // The first question of a conversation started here; it is the title until the server has one.
  firstText?: string;
  started: boolean;
}

// `sessionId`: the conversation to open first. `onOpen`: tells the page which conversation is
// open (null for a new one), so the page can keep it in the URL.
export function ChatPanel({
  dashboardId,
  sessionId,
  onOpen,
}: {
  dashboardId?: string;
  sessionId?: string;
  onOpen?: (sessionId: string | null) => void;
}) {
  const sessions = useSessions();
  const { mutateAsync: createSession } = useCreateSession();
  const count = useRef(0);
  const [open, setOpen] = useState<Open>(() =>
    sessionId ? { key: sessionId, sessionId, started: false } : { key: 'new-0', sessionId: null, started: true },
  );
  const history = useHistory(open.started ? null : open.sessionId);
  const all = sessions.data ?? [];
  const active = all.find((session) => session.id === open.sessionId);
  // The first message gives a session its title, so a session without a title holds no message.
  // The list leaves these out; only the open one shows.
  const listed = all
    .filter((session) => session.title !== '' || session.id === open.sessionId)
    .map((session) =>
      session.title === '' && session.id === open.sessionId && open.firstText
        ? { ...session, title: open.firstText }
        : session,
    );
  const title = active?.title || open.firstText || s.untitled;

  // The server gets a session only when the user sends the first question: no empty sessions.
  const start = useCallback(
    async (text: string) => {
      const session = await createSession();
      setOpen((now) => ({ ...now, sessionId: session.id, firstText: text }));
      onOpen?.(session.id);
      return session.id;
    },
    [createSession, onOpen],
  );

  return (
    <section
      aria-labelledby="chat-title"
      // The panel takes the height of the window; the negative margin gives it part of the page's bottom padding.
      className="-mb-10 flex h-[calc(100dvh-6.75rem)] min-h-120 overflow-hidden rounded-xl border border-border-default bg-bg-surface shadow-card"
    >
      <h1 id="chat-title" className="sr-only">
        {s.title}
      </h1>
      <SessionList
        sessions={listed}
        activeId={open.sessionId}
        failed={sessions.isError}
        onSelect={(id) => {
          setOpen({ key: id, sessionId: id, started: false });
          onOpen?.(id);
        }}
        onNew={() => {
          count.current += 1;
          setOpen({ key: `new-${count.current}`, sessionId: null, started: true });
          onOpen?.(null);
        }}
      />
      <div className="flex min-w-0 flex-1 flex-col">
        <Header title={title} session={active} dashboardId={dashboardId} />
        {open.started ? (
          <Conversation key={open.key} sessionId={open.sessionId} history={NO_HISTORY} dashboardId={dashboardId} start={start} />
        ) : history.isError ? (
          <div className="px-10 py-6">
            <Alert status="error" title={s.historyFailed} />
          </div>
        ) : history.data ? (
          <Conversation key={open.key} sessionId={open.sessionId} history={history.data} dashboardId={dashboardId} start={start} />
        ) : (
          <HistoryLoading />
        )}
      </div>
    </section>
  );
}
