import { render, screen } from '@testing-library/react';
import { formatCell, isNamed, isRatio } from './format';
import { MetricMark } from './MetricMark';
import { CellContent, NameMark } from './TableCell';
import { WidgetTypeIcon } from './WidgetTypeIcon';

describe('table cell format', () => {
  it('[REQ-024] a share shows as a percentage, a count gets separators, other numbers stay as they are', () => {
    expect(formatCell('overdue_share', 0.3143)).toBe('31.4%');
    expect(formatCell('sprint_completion', 1)).toBe('100%');
    expect(formatCell('hours', 46210.5)).toBe('46,210.5');
    expect(formatCell('open_deal_value', 1250000)).toBe('1,250,000');
    expect(formatCell('won_deals', 1200)).toBe('1,200');
    expect(formatCell('open_tasks', 2400)).toBe('2,400');
    expect(formatCell('absence_days', 1250)).toBe('1,250');
    expect(formatCell('hours_30d', 1250.5)).toBe('1,250.5');
    // The records of a joined widget name the app of each linked project.
    expect(formatCell('source', 'jira')).toBe('Jira');
    expect(formatCell('source', 'other')).toBe('other');
    // A number of an uploaded file can be a year or a code.
    expect(formatCell('year', 2026)).toBe(2026);
    expect(formatCell(undefined, 2026)).toBe(2026);
    expect(formatCell('project', 'Mobile App')).toBe('Mobile App');
    expect(formatCell('project', null)).toBe('');
    expect(isRatio('billable_ratio')).toBe(true);
    expect(isRatio(undefined)).toBe(false);
    expect(isNamed('person')).toBe(true);
    expect(isNamed('month')).toBe(false);
  });

  it('[REQ-076] a share cell shows a decorative bar next to the percentage; other cells are text only', () => {
    const { container, rerender } = render(<CellContent column="overdue_share" cell={0.25} />);
    expect(screen.getByText('25%')).toBeInTheDocument();
    const bar = container.querySelector('[aria-hidden="true"]');
    expect(bar?.firstElementChild).toHaveStyle({ width: '25%' });
    rerender(<CellContent column="open_bugs" cell={1284} />);
    expect(container).toHaveTextContent('1,284');
    expect(container.querySelector('[aria-hidden="true"]')).toBeNull();
    rerender(<CellContent column="overdue_share" cell={null} />);
    expect(container).toHaveTextContent('');
  });

  it('[REQ-076] a named column gets initials; a column of another kind and an empty name get none', () => {
    const { container, rerender } = render(<NameMark column="project" cell="Mobile App" />);
    expect(container.querySelector('[data-initials="MA"]')).toBeInTheDocument();
    rerender(<NameMark column="month" cell="2026-01" />);
    expect(container).toBeEmptyDOMElement();
    rerender(<NameMark column="project" cell="" />);
    expect(container).toBeEmptyDOMElement();
    rerender(<NameMark column="project" cell={12} />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe('metric and widget type marks', () => {
  it('[REQ-076] each metric has its own tone; an uploaded dataset and an unknown metric share the neutral mark', () => {
    const { container } = render(
      <>
        <MetricMark metric="hours" />
        <MetricMark metric="billable_ratio" />
        <MetricMark metric="pipeline" />
        <MetricMark metric="delivery_health" size="md" />
        <MetricMark metric={null} />
        <MetricMark metric="unknown" />
      </>,
    );
    const marks = [...container.children];
    expect(marks.map((m) => m.getAttribute('aria-hidden'))).toEqual(Array(6).fill('true'));
    expect(marks[0]).toHaveClass('bg-bg-brand-subtle');
    expect(marks[1]).toHaveClass('bg-accent-teal-bg');
    expect(marks[2]).toHaveClass('bg-accent-violet-bg');
    expect(marks[3]).toHaveClass('bg-accent-orange-bg', 'size-9');
    expect(marks[4]).toHaveClass('bg-bg-muted');
    expect(marks[5]).toHaveClass('bg-bg-muted');
  });

  it('[REQ-076] each widget type has a decorative icon', () => {
    const { container } = render(
      <>
        <WidgetTypeIcon type="kpi" />
        <WidgetTypeIcon type="bar" />
        <WidgetTypeIcon type="line" />
        <WidgetTypeIcon type="table" className="size-4" />
      </>,
    );
    const icons = [...container.querySelectorAll('svg')];
    expect(icons).toHaveLength(4);
    expect(new Set(icons.map((i) => i.innerHTML)).size).toBe(4);
    expect(icons.every((i) => i.getAttribute('aria-hidden') === 'true')).toBe(true);
    expect(icons[3]).toHaveClass('size-4');
  });
});
