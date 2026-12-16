import { createContext } from 'react';

// The place in the frame of a dashboard widget (next to its title) where the widget puts its own controls,
// for example "Show as table". Null: the widget stands alone and shows the controls in its own header.
export const WidgetActionsContext = createContext<HTMLElement | null>(null);
