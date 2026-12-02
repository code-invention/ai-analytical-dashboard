import { loginUrl } from '@/api/client';
import { strings } from '@/strings';

export function NoAccessPage() {
  return (
    <>
      <h1 className="text-2xl font-semibold">{strings.noAccessTitle}</h1>
      <p className="mt-2 text-text-secondary">{strings.noAccessBody}</p>
      <p className="mt-4">
        <a href={loginUrl('/')} className="underline underline-offset-4">
          {strings.signIn}
        </a>
      </p>
    </>
  );
}
