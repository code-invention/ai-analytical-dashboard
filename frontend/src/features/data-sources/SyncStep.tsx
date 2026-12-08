import { Button } from '@/components/ui/button';
import { connectStrings as c } from './connect-strings';
import { Footer, useGuard, type StepProps } from './StepParts';
import { JiraChoice } from './JiraChoice';
import { TeamosChoice } from './TeamosChoice';
import { syncStrings as t } from './sync-strings';

// Step 3: what to sync. MOCO and HubSpot have nothing to choose; MOCO shows no area control (REQ-086).
export function SyncStep(props: StepProps) {
  if (props.source === 'teamos') return <TeamosChoice {...props} />;
  if (props.source === 'jira') return <JiraChoice {...props} />;
  return <NothingToChoose {...props} />;
}

function NothingToChoose({ source, guardRef, footerEl, onClose, onNext }: StepProps) {
  useGuard(guardRef, false);
  return (
    <>
      <p className="text-body">{t.nothingToChoose(source)}</p>
      <Footer el={footerEl}>
        <Button key="close" variant="secondary" onClick={onClose}>
          {c.close}
        </Button>
        <Button key="next" onClick={onNext}>
          {c.next}
        </Button>
      </Footer>
    </>
  );
}
