import { createRoute } from '@tanstack/react-router';
import { rootRoute } from './__root';
import { ChatPanel } from '@/features/chat/ChatPanel';

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

// The dashboard the chat was opened from; anything that is not a UUID is dropped.
export function validateChatSearch(search: Record<string, unknown>): {
  dashboardId?: string;
} {
  const id = search.dashboardId;
  return typeof id === 'string' && UUID.test(id) ? { dashboardId: id } : {};
}

function ChatPage() {
  return <ChatPanel dashboardId={chatRoute.useSearch().dashboardId} />;
}

export const chatRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/chat',
  validateSearch: validateChatSearch,
  component: ChatPage,
});
