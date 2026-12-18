import { Check, Copy, Loader2, Sparkles } from 'lucide-react';
import { Alert } from '@/components/ui/alert';
import { Button } from '@/components/ui/button';
import { AnswerSources } from './AnswerSources';
import { ChatWidget } from './ChatWidget';
import { Markdown } from './Markdown';
import { asProposal } from './proposal';
import { ProposalCard } from './ProposalCard';
import { chatStrings as s } from './strings';
import type { ChatMessage } from './useChatStream';

// Status steps while the answer streams: done steps get a check, the last one a spinner (REQ-035).
function Steps({ steps }: { steps: string[] }) {
  return (
    <ul
      aria-label={s.stepsLabel}
      aria-live="polite"
      className="flex flex-col gap-1.5 rounded-lg border border-border-default bg-bg-subtle p-3"
    >
      {steps.map((step, i) => {
        const current = i === steps.length - 1;
        return (
          <li key={i} className="flex items-center gap-2 text-body text-text-secondary">
            {current ? (
              <Loader2
                aria-hidden="true"
                className="size-4 animate-spin text-action-primary motion-reduce:animate-none"
              />
            ) : (
              <Check aria-hidden="true" className="size-4 text-success-fg" />
            )}
            <span>{step}</span>
            <span className="sr-only">{current ? s.stepCurrent : s.stepDone}</span>
          </li>
        );
      })}
    </ul>
  );
}

// `superseded`: the user sent a later message, which ends a proposal that nobody decided (REQ-042).
export function MessageItem({
  message,
  busy,
  superseded = false,
}: {
  message: ChatMessage;
  busy: boolean;
  superseded?: boolean;
}) {
  if (message.role === 'user') {
    return (
      <li className="flex justify-end">
        <div className="max-w-[70%] rounded-xl rounded-br-xs bg-ink-900 px-4 py-2.5 text-text-inverse shadow-strong">
          <p className="sr-only">{s.you}</p>
          <p className="whitespace-pre-wrap text-body">{message.text}</p>
        </div>
      </li>
    );
  }
  return (
    <li className="flex flex-col gap-2">
      <p className="flex items-center gap-2 text-label text-text-secondary">
        <span className="flex size-6 items-center justify-center rounded-md bg-brand-tile text-text-on-brand shadow-brand">
          <Sparkles aria-hidden="true" className="size-3.5" strokeWidth={1.75} />
        </span>
        <span className="sr-only">{s.assistant}: </span>
        {s.aiLabel}
      </p>
      {busy && message.steps.length > 0 && <Steps steps={message.steps} />}
      {busy && message.steps.length === 0 && !message.text && !message.error && (
        <p className="text-body text-text-secondary">{s.sending}</p>
      )}
      {message.text && <Markdown>{message.text}</Markdown>}
      {message.widgets.map((widget, i) => (
        <div key={i} className="mt-2">
          <ChatWidget spec={widget} />
        </div>
      ))}
      {(message.proposals ?? []).map((raw, i) => {
        const proposal = asProposal(raw);
        return proposal && <ProposalCard key={proposal.id + i} proposal={proposal} superseded={superseded} />;
      })}
      {message.sources !== undefined && <AnswerSources sources={message.sources} />}
      {message.text && !busy && (
        <div className="-ml-2">
          <Button
            variant="ghost"
            size="sm"
            aria-label={s.copyAnswer}
            onClick={() => void navigator.clipboard?.writeText(message.text)}
          >
            <Copy aria-hidden="true" className="size-4 text-text-muted" strokeWidth={1.75} />
            {s.copy}
          </Button>
        </div>
      )}
      {message.error && (
        <Alert status="error" title={s.errorTitle}>
          {message.error}
        </Alert>
      )}
    </li>
  );
}
