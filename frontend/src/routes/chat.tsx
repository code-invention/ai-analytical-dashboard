import { createRoute } from '@tanstack/react-router';
import { rootRoute } from './__root';
import { ChatPanel } from '@/features/chat/ChatPanel';

export const chatRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: '/chat',
  component: ChatPanel,
});
