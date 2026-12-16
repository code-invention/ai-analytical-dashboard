import type { Me } from '@/api/me';
import { strings } from '@/strings';

export function displayName(me: Me) {
  return me.name ?? me.email ?? strings.userFallback;
}

function initials(me: Me) {
  const words = (displayName(me).split('@')[0] ?? '').split(/[\s._-]+/).filter(Boolean);
  const [first = '?', second] = words;
  return (second ? first.charAt(0) + second.charAt(0) : first.slice(0, 2)).toUpperCase();
}

export function Avatar({ me }: { me: Me }) {
  return (
    // Initials come from CSS content: the account button is named by aria-label, and axe flags visible text that is not in the name.
    <span
      aria-hidden="true"
      data-initials={initials(me)}
      className="flex size-8 shrink-0 items-center justify-center rounded-full bg-brand-tile text-caption font-semibold text-text-on-brand shadow-brand ring-2 ring-bg-surface after:content-[attr(data-initials)]"
    />
  );
}
