import { Check } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { connectStrings as c } from './connect-strings';
import { dataSourcesStrings as s } from './strings';
import { Footer, useGuard, useSave, type StepProps } from './StepParts';
import { AsanaChoice } from './AsanaChoice';
import { JiraChoice } from './JiraChoice';
import { TeamosChoice } from './TeamosChoice';
import { syncStrings as t } from './sync-strings';

// Step 3: what to sync. MOCO and HubSpot have nothing to choose; MOCO shows no area control (REQ-086).
export function SyncStep(props: StepProps) {
  if (props.source === 'teamos') return <TeamosChoice {...props} />;
  if (props.source === 'jira') return <JiraChoice {...props} />;
  if (props.source === 'asana') return <AsanaChoice {...props} />;
  return <NothingToChoose {...props} />;
}

// The source turns on with its first save: the scheduler queues sync runs for enabled sources only.
function NothingToChoose(props: StepProps) {
  const { source, guardRef, footerEl, onClose } = props;
  const { saving, error, save } = useSave(props);
  useGuard(guardRef, saving);
  return (
    <>
      <p className="text-label text-text-primary">{t.importsHeading(s.sourceName(source))}</p>
      <ul className="mt-2 space-y-1.5 text-body">
        {t.imports(source).map((item) => (
          <li key={item} className="flex items-center gap-2">
            <Check aria-hidden="true" className="size-4 shrink-0 text-success-fg" />
            {item}
          </li>
        ))}
      </ul>
      <p className="mt-3 text-caption text-text-secondary">{t.nothingToChoose}</p>
      {error && (
        <p role="alert" className="mt-3 text-body text-error-fg">
          {error}
        </p>
      )}
      <Footer el={footerEl}>
        <Button key="close" variant="secondary" onClick={onClose}>
          {c.close}
        </Button>
        <Button key="next" loading={saving} onClick={() => void save({})}>
          {c.next}
        </Button>
      </Footer>
    </>
  );
}
