import { TriangleAlert } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import type { AtRiskProject } from './api';
import { riskStrings as s } from './strings';

// The badge is symbol + word; the triggered rules follow as text (REQ-032, REQ-076).
export function AtRiskBadge({ project }: { project: AtRiskProject }) {
  return (
    <div className="flex flex-col items-start gap-1">
      <Badge status="warning">
        <TriangleAlert aria-hidden="true" className="size-3" />
        {s.badge}
      </Badge>
      <ul aria-label={s.rulesLabel(project.projectName)} className="list-disc pl-5 text-caption text-text-secondary">
        {project.rules.map((r) => (
          <li key={r.rule}>{r.text}</li>
        ))}
      </ul>
    </div>
  );
}
