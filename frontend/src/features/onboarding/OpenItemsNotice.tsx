import { Link } from '@tanstack/react-router';
import { CircleAlert } from 'lucide-react';
import { Alert } from '@/components/ui/alert';
import { blockStrings as s, onboardingStrings } from './strings';
import type { ConfigKey } from './api';

// Names the open setup items in text and links to the checklist (REQ-088).
export function OpenItemsNotice({ keys }: { keys: ConfigKey[] }) {
  const titles = keys.map((k) => onboardingStrings.items[k].title);
  return (
    <Alert className="mb-4" status="warning" icon={<CircleAlert className="size-4" />} title={s.title}>
      <p>{s.body(titles)}</p>
      <Link to="/admin/onboarding" className="mt-1 inline-flex min-h-6 items-center rounded-xs text-label text-text-link hover:underline">
        {s.link}
      </Link>
    </Alert>
  );
}
