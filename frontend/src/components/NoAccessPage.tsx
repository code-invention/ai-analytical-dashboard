import { LockKeyhole, LogIn } from 'lucide-react';
import { loginUrl } from '@/api/client';
import { Button } from '@/components/ui/button';
import { strings } from '@/strings';

type NoAccessPageProps = { title?: string; description?: string; showSignIn?: boolean };

// A page that the user cannot open: one centred card that says why and what to do.
export function NoAccessPage({
  title = strings.noAccessTitle,
  description = strings.noAccessBody,
  showSignIn = true,
}: NoAccessPageProps) {
  return (
    <div className="flex min-h-[60dvh] items-center justify-center">
      <div className="flex w-full max-w-lg flex-col items-center rounded-xl border border-border-default bg-bg-surface px-10 py-12 text-center shadow-card">
        <span aria-hidden="true" className="relative mb-6 flex size-20 items-center justify-center">
          <span className="absolute inset-0 rounded-full border border-border-subtle" />
          <span className="absolute inset-2.5 rounded-full border border-border-default" />
          <span className="relative flex size-11 items-center justify-center rounded-lg bg-ink-950 text-text-inverse shadow-strong">
            <LockKeyhole className="size-5" strokeWidth={1.75} />
          </span>
        </span>
        <h1 className="text-title text-text-primary">{title}</h1>
        <p className="mt-2 text-body text-text-secondary">{description}</p>
        {showSignIn && (
          <Button asChild className="mt-6">
            <a href={loginUrl('/')}>
              <LogIn aria-hidden="true" className="size-4" strokeWidth={1.75} />
              {strings.signIn}
            </a>
          </Button>
        )}
      </div>
    </div>
  );
}
