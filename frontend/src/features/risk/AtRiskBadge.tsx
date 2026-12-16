import { TriangleAlert } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import type { AtRiskProject } from './api';
import { riskStrings as s } from './strings';

// The badge is symbol + word; the triggered rules follow as text (REQ-032, REQ-076).
export function AtRiskBadge({ project }: { project: AtRiskProject }) {
  return (
    <div className="flex flex-col items-start gap-2">
      <Badge status="warning">{s.badge}</Badge>
      <ul aria-label={s.rulesLabel(project.projectName)} className="flex flex-col gap-1.5 text-caption text-text-secondary">
        {project.rules.map((r) => (
          <li key={r.rule} className="flex items-start gap-2">
            <TriangleAlert aria-hidden="true" className="mt-px size-3.5 shrink-0 text-warning" strokeWidth={2} />
            {r.text}
          </li>
        ))}
      </ul>
    </div>
  );
}
