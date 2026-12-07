import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useRef, useState } from 'react';
import { apiFetch } from '@/api/client';
import { chatStrings as s } from './strings';

export interface ChatMessage {
  role: 'user' | 'assistant';
  text: string;
  steps: string[];
  widgets: unknown[];
  sources?: unknown;
  proposals?: unknown[];
  error?: string;
}

interface ChatEvent {
  event: string;
  text?: string;
  widget?: unknown;
  proposal?: unknown;
  sources?: unknown;
}

function parseFrame(frame: string): ChatEvent | null {
  const data = frame
    .split('\n')
    .filter((line) => line.startsWith('data:'))
    .map((line) => line.slice(5).trimStart())
    .join('\n');
  if (!data) return null; // a comment heartbeat has no data line
  try {
    return JSON.parse(data) as ChatEvent;
  } catch {
    return null;
  }
}

async function* readEvents(body: ReadableStream<Uint8Array>): AsyncGenerator<ChatEvent> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  try {
    for (;;) {
      const { done, value } = await reader.read();
      buffer += decoder.decode(value, { stream: !done }).replace(/\r\n/g, '\n');
      const frames = buffer.split('\n\n');
      buffer = done ? '' : (frames.pop() ?? '');
      for (const frame of frames) {
        const event = parseFrame(frame);
        if (event) yield event;
      }
      if (done) return;
    }
  } finally {
    reader.cancel().catch(() => undefined);
  }
}

const failureText = (status: number) =>
  status === 429 ? s.capReached : status === 503 ? s.unavailable : s.requestFailed;

// Streams one answer at a time into the message list; text shows as the tokens arrive (REQ-035).
export function useChatStream(sessionId: string, history: ChatMessage[], dashboardId?: string) {
  const [messages, setMessages] = useState<ChatMessage[]>(history);
  const [streaming, setStreaming] = useState(false);
  const client = useQueryClient();
  const abort = useRef<AbortController | null>(null);

  useEffect(() => () => abort.current?.abort(), []);

  const patchAnswer = useCallback((patch: (answer: ChatMessage) => ChatMessage) => {
    setMessages((all) => [...all.slice(0, -1), patch(all[all.length - 1]!)]);
  }, []);

  const send = useCallback(
    async (text: string) => {
      const controller = new AbortController();
      abort.current = controller;
      setStreaming(true);
      setMessages((all) => [
        ...all,
        { role: 'user', text, steps: [], widgets: [] },
        { role: 'assistant', text: '', steps: [], widgets: [] },
      ]);
      let finished = false;
      try {
        const response = await apiFetch(`/api/chat/sessions/${sessionId}/messages`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(dashboardId ? { text, dashboardId } : { text }),
          signal: controller.signal,
        });
        if (!response.ok || !response.body) {
          patchAnswer((a) => ({ ...a, error: failureText(response.status) }));
          return;
        }
        for await (const event of readEvents(response.body)) {
          if (event.event === 'token') patchAnswer((a) => ({ ...a, text: a.text + (event.text ?? '') }));
          else if (event.event === 'status')
            patchAnswer((a) => ({
              ...a,
              steps: [...a.steps, event.text ?? ''],
            }));
          else if (event.event === 'widget' && event.widget)
            patchAnswer((a) => ({
              ...a,
              widgets: [...a.widgets, event.widget!],
            }));
          else if (event.event === 'proposal' && event.proposal)
            patchAnswer((a) => ({ ...a, proposals: [...(a.proposals ?? []), event.proposal] }));
          else if (event.event === 'sources' && event.sources) patchAnswer((a) => ({ ...a, sources: event.sources }));
          else if (event.event === 'error') patchAnswer((a) => ({ ...a, error: event.text ?? s.interrupted }));
          else if (event.event === 'done') finished = true;
        }
        if (!finished) patchAnswer((a) => (a.error ? a : { ...a, error: s.interrupted }));
      } catch {
        if (!controller.signal.aborted) patchAnswer((a) => ({ ...a, error: s.requestFailed }));
      } finally {
        if (!controller.signal.aborted) {
          setStreaming(false);
          // The first answer sets the session title; refresh the list.
          void client.invalidateQueries({ queryKey: ['chat', 'sessions'] });
        }
      }
    },
    [sessionId, dashboardId, patchAnswer, client],
  );

  return { messages, streaming, send };
}
