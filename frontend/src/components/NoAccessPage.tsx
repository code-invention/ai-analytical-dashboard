import { loginUrl } from '@/api/client';
import { PageHeader } from '@/components/shell/PageHeader';
import { strings } from '@/strings';

export function NoAccessPage() {
  return (
    <>
      <PageHeader title={strings.noAccessTitle} meta={strings.noAccessBody} />
      <p>
        <a href={loginUrl('/')} className="text-text-link underline underline-offset-4">
          {strings.signIn}
        </a>
      </p>
    </>
  );
}
