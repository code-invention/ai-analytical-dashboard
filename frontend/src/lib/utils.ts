import { clsx, type ClassValue } from 'clsx';
import { extendTailwindMerge } from 'tailwind-merge';

// The design-system type sizes (text-body, text-label, ...) are font sizes, not colours. Without this,
// twMerge drops either the size or the colour when both are in one class list.
const twMerge = extendTailwindMerge({
  extend: {
    classGroups: {
      'font-size': [
        {
          text: [
            'display',
            'heading-1',
            'title',
            'heading-2',
            'heading-3',
            'subhead',
            'body-lg',
            'body',
            'label',
            'caption',
            'code',
            'overline',
            'metric-lg',
            'metric',
            'metric-sm',
          ],
        },
      ],
    },
  },
});

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
