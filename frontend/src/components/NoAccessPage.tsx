import { strings } from '@/strings';

export function NoAccessPage() {
  return (
    <>
      <h1 className="text-2xl font-semibold">{strings.noAccessTitle}</h1>
      <p className="mt-2 text-slate-700">{strings.noAccessBody}</p>
    </>
  );
}
