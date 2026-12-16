import * as React from 'react';
import { cn } from '@/lib/utils';

export type Tone = 'brand' | 'teal' | 'violet' | 'orange' | 'pink' | 'sky' | 'lime' | 'neutral';

// A tint and a text colour that passes 4.5:1 on it (tokens in index.css).
export const toneClasses: Record<Tone, string> = {
  brand: 'bg-bg-brand-subtle text-info-fg',
  teal: 'bg-accent-teal-bg text-accent-teal-fg',
  violet: 'bg-accent-violet-bg text-accent-violet-fg',
  orange: 'bg-accent-orange-bg text-accent-orange-fg',
  pink: 'bg-accent-pink-bg text-accent-pink-fg',
  sky: 'bg-accent-sky-bg text-accent-sky-fg',
  lime: 'bg-accent-lime-bg text-accent-lime-fg',
  neutral: 'bg-bg-muted text-text-secondary',
};

// The solid colour of each tone, for a mark such as a bar or a dot.
export const toneSolidClasses: Record<Tone, string> = {
  brand: 'bg-action-primary',
  teal: 'bg-accent-teal',
  violet: 'bg-accent-violet',
  orange: 'bg-accent-orange',
  pink: 'bg-accent-pink',
  sky: 'bg-accent-sky',
  lime: 'bg-accent-lime',
  neutral: 'bg-chart-6',
};

const TONES: Tone[] = ['brand', 'teal', 'violet', 'orange', 'pink', 'sky', 'lime'];

// The same name always gets the same tone, so a person or a client keeps one colour on every page.
export function toneFor(name: string): Tone {
  let hash = 0;
  for (const char of name) hash = (hash * 31 + (char.codePointAt(0) ?? 0)) % 9973;
  return TONES[hash % TONES.length] ?? 'brand';
}

export function initialsOf(name: string): string {
  const words = (name.split('@')[0] ?? '').split(/[\s._-]+/).filter(Boolean);
  const [first = '?', second] = words;
  return (second ? first.charAt(0) + second.charAt(0) : first.slice(0, 2)).toUpperCase();
}

const sizes = {
  sm: 'size-7 rounded-sm [&>svg]:size-4',
  md: 'size-9 rounded-md [&>svg]:size-4.5',
  lg: 'size-11 rounded-lg [&>svg]:size-5',
};

type IconTileProps = React.ComponentProps<'span'> & {
  tone?: Tone | 'solid' | 'ink';
  size?: keyof typeof sizes;
};

// Decoration: the text next to the tile carries the meaning.
export function IconTile({ tone = 'brand', size = 'md', className, ...props }: IconTileProps) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        'flex shrink-0 items-center justify-center',
        sizes[size],
        tone === 'solid'
          ? 'bg-brand-tile text-text-on-brand shadow-brand'
          : tone === 'ink'
            ? 'bg-ink-950 text-text-inverse shadow-strong'
            : toneClasses[tone],
        className,
      )}
      {...props}
    />
  );
}

type InitialsProps = { name: string; size?: 'sm' | 'md' | 'lg'; shape?: 'circle' | 'square'; className?: string };

const initialsSizes = { sm: 'size-6 text-overline', md: 'size-8 text-caption', lg: 'size-11 text-body' };

// Initials come from CSS content: the name stands next to it, and a second copy as text would be read twice.
export function Initials({ name, size = 'md', shape = 'circle', className }: InitialsProps) {
  return (
    <span
      aria-hidden="true"
      data-initials={initialsOf(name)}
      className={cn(
        'flex shrink-0 items-center justify-center font-semibold after:content-[attr(data-initials)]',
        shape === 'circle' ? 'rounded-full' : size === 'lg' ? 'rounded-lg' : 'rounded-md',
        initialsSizes[size],
        toneClasses[toneFor(name)],
        className,
      )}
    />
  );
}
