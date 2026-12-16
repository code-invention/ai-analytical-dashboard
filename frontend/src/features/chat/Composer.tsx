import { ArrowUp, Sparkles } from 'lucide-react';
import { useRef, useState, type FormEvent, type KeyboardEvent } from 'react';
import { Kbd } from '@/components/ui/kbd';
import { chatStrings as s } from './strings';

const MAX = 4000; // the API limit on one message

interface Props {
  streaming: boolean;
  showSuggestions: boolean;
  onSend: (text: string) => void;
}

export function Composer({ streaming, showSuggestions, onSend }: Props) {
  const [draft, setDraft] = useState('');
  const input = useRef<HTMLTextAreaElement>(null);
  const ready = draft.trim() !== '' && !streaming;

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    const text = draft.trim();
    if (!text || streaming) return;
    setDraft('');
    input.current?.focus();
    onSend(text);
  };
  // Enter sends; Shift+Enter adds a new line.
  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      submit();
    }
  };

  return (
    <div className="flex flex-col gap-2">
      {showSuggestions && (
        <ul aria-label={s.suggestionsLabel} className="flex flex-wrap gap-2">
          {s.suggestions.map((text) => (
            <li key={text}>
              <button
                type="button"
                onClick={() => {
                  setDraft(text);
                  input.current?.focus();
                }}
                className="group flex items-center gap-2 rounded-full border border-border-default bg-bg-surface py-1.5 pl-2.5 pr-3.5 text-label font-normal text-text-secondary shadow-xs transition-colors hover:border-border-strong hover:text-text-primary"
              >
                <Sparkles aria-hidden="true" className="size-3.5 text-action-primary" strokeWidth={1.75} />
                {text}
              </button>
            </li>
          ))}
        </ul>
      )}
      <form
        onSubmit={submit}
        className="flex flex-col gap-2 rounded-xl border border-border-control bg-bg-surface py-3 pl-4 pr-3 shadow-card transition-shadow focus-within:border-action-primary focus-within:ring-4 focus-within:ring-bg-brand-subtle"
      >
        <label htmlFor="chat-input" className="sr-only">
          {s.inputLabel}
        </label>
        <textarea
          id="chat-input"
          ref={input}
          rows={2}
          maxLength={MAX}
          placeholder={s.placeholder}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={onKeyDown}
          className="resize-none bg-transparent text-body outline-none placeholder:text-text-muted"
        />
        <div className="flex items-center justify-end gap-3">
          <span aria-hidden="true" className="mr-auto flex items-center gap-1.5 text-caption text-text-muted">
            <Kbd>Enter</Kbd>
            {s.sendHint}
          </span>
          <span className="font-mono text-caption text-text-muted">{s.count(draft.length, MAX)}</span>
          <button
            type="submit"
            aria-label={s.sendMessage}
            disabled={!ready}
            className="flex size-9 items-center justify-center rounded-md bg-action-primary text-text-on-brand shadow-brand hover:bg-action-primary-hover disabled:cursor-not-allowed disabled:bg-bg-muted disabled:text-text-disabled disabled:shadow-none"
          >
            <ArrowUp aria-hidden="true" className="size-4" />
          </button>
        </div>
      </form>
      <p className="text-center text-caption text-text-muted">{s.disclaimer}</p>
    </div>
  );
}
