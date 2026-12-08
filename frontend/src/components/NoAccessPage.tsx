import { loginUrl } from '@/api/client';
import { PageHeader } from '@/components/shell/PageHeader';
import { strings } from '@/strings';

type NoAccessPageProps = { title?: string; description?: string; showSignIn?: boolean };

export function NoAccessPage({
  title = strings.noAccessTitle,
  description = strings.noAccessBody,
  showSignIn = true,
}: NoAccessPageProps) {
  return (
    <>
      <PageHeader title={title} meta={description} />
      {showSignIn && (
        <p>
          <a href={loginUrl('/')} className="text-text-link underline underline-offset-4">
            {strings.signIn}
          </a>
        </p>
      )}
    </>
  );
}
