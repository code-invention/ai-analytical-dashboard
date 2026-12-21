import { useCallback } from 'react';
import { createRoute } from '@tanstack/react-router';
import { rootRoute } from './__root';
import { ChatPanel } from '@/features/chat/ChatPanel';

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

const uuid = (value: unknown) => (typeof value === 'string' && UUID.test(value) ? value : undefined);

// `dashboardId`: the dashboard the chat was opened from. `sessionId`: the open conversation, so a
// link back from a preview and a reload show it again. Anything that is not a UUID is dropped.
export function validateChatSearch(search: Record<string, unknown>): {
  dashboardId?: string;
  sessionId?: string;
} {
  const dashboardId = uuid(search.dashboardId);
  const sessionId = uuid(search.sessionId);
  return { ...(dashboardId && { dashboardId }), ...(sessionId && { sessionId }) };
}

function ChatPage() {
  const { dashboardId, sessionId } = chatRoute.useSearch();
  const navigate = chatRoute.useNavigate();
  // Replace, not push: the Back button leaves the chat and does not step through conversations.
  const onOpen = useCallback(
    (id: string | null) =>
      void navigate({
        search: (now) => ({ ...(now.dashboardId && { dashboardId: now.dashboardId }), ...(id && { sessionId: id }) }),
        replace: true,
      }),
    [navigate],
  );
  return <ChatPanel dashboardId={dashboardId} sessionId={sessionId} onOpen={onOpen} />;
}

export const chatRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/chat',
  validateSearch: validateChatSearch,
  component: ChatPage,
});
