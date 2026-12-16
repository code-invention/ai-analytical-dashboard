import { render, screen } from '@testing-library/react';
import { axe } from 'jest-axe';
import { IconTile, Initials, initialsOf, toneClasses, toneFor } from './icon-tile';
import { Kbd } from './kbd';
import { Meter } from './meter';
import { StatCard } from './stat-card';

describe('Meter', () => {
  it('[REQ-076] with a label it is a meter with a value text; the fill follows the value', () => {
    render(<Meter value={0.62} label="Tokens" valueText="62% of the cap" tone="warning" />);
    const meter = screen.getByRole('meter', { name: 'Tokens' });
    expect(meter).toHaveAttribute('aria-valuenow', '62');
    expect(meter).toHaveAttribute('aria-valuetext', '62% of the cap');
    expect(meter.firstElementChild).toHaveStyle({ width: '62%' });
    expect(meter.firstElementChild).toHaveClass('bg-warning');
  });

  it('[REQ-076] without a label it is decoration, and a value outside 0 to 1 stays inside the track', () => {
    const { container } = render(
      <>
        <Meter value={1.4} size="sm" />
        <Meter value={-2} />
        <Meter value={Number.NaN} />
      </>,
    );
    expect(screen.queryByRole('meter')).not.toBeInTheDocument();
    const [over, under, none] = [...container.children];
    expect(over).toHaveAttribute('aria-hidden', 'true');
    expect(over).toHaveClass('h-1');
    expect(over?.firstElementChild).toHaveStyle({ width: '100%' });
    expect(under?.firstElementChild).toHaveStyle({ width: '0%' });
    expect(none?.firstElementChild).toHaveStyle({ width: '0%' });
  });
});

describe('IconTile and Initials', () => {
  it('[REQ-076] the tile is decoration and takes a tone, the solid brand tile or the ink tile', () => {
    render(
      <>
        <IconTile data-testid="tone" tone="teal" size="sm" />
        <IconTile data-testid="solid" tone="solid" />
        <IconTile data-testid="ink" tone="ink" size="lg" />
      </>,
    );
    expect(screen.getByTestId('tone')).toHaveAttribute('aria-hidden', 'true');
    expect(screen.getByTestId('tone')).toHaveClass('bg-accent-teal-bg', 'text-accent-teal-fg', 'size-7');
    expect(screen.getByTestId('solid')).toHaveClass('bg-brand-tile', 'size-9');
    expect(screen.getByTestId('ink')).toHaveClass('bg-ink-950', 'size-11');
  });

  it('[REQ-076] a name always gets the same tone and the same initials', () => {
    expect(toneFor('Fabrikam Demo GmbH')).toBe(toneFor('Fabrikam Demo GmbH'));
    expect(Object.keys(toneClasses)).toContain(toneFor('Ada Example'));
    expect(initialsOf('Ada Example')).toBe('AE');
    expect(initialsOf('ada.example@orbit-demo.test')).toBe('AE');
    expect(initialsOf('Mobile')).toBe('MO');
    expect(initialsOf('')).toBe('?');
  });

  it('[REQ-076] the initials come from CSS, so a screen reader does not read the name twice', () => {
    const { container } = render(
      <>
        <Initials name="Ada Example" />
        <Initials name="Fabrikam Demo GmbH" shape="square" size="lg" />
        <Initials name="Mobile" shape="square" size="sm" />
      </>,
    );
    const [person, client, team] = [...container.children];
    expect(person).toHaveAttribute('data-initials', 'AE');
    expect(person).toHaveAttribute('aria-hidden', 'true');
    expect(person).toHaveTextContent('');
    expect(person).toHaveClass('rounded-full');
    expect(client).toHaveClass('rounded-lg', 'size-11');
    expect(team).toHaveClass('rounded-md', 'size-6');
  });
});

describe('Kbd and StatCard', () => {
  it('[REQ-076] a key cap has a light and an ink form', () => {
    render(
      <>
        <Kbd>Esc</Kbd>
        <Kbd inverse>K</Kbd>
      </>,
    );
    expect(screen.getByText('Esc')).toHaveClass('bg-bg-surface');
    expect(screen.getByText('K')).toHaveClass('bg-nav-raised');
  });

  it('[REQ-076] a stat card shows value, unit, a change chip with a word, a tile and extra content', async () => {
    const { container } = render(
      <StatCard label="Hours" value="3,524.9" unit="h" delta="7% above target" tone="success" sub="This month" icon={<IconTile />}>
        <Meter value={0.5} />
      </StatCard>,
    );
    expect(screen.getByText('3,524.9')).toHaveClass('text-metric');
    expect(screen.getByText('h')).toBeInTheDocument();
    expect(screen.getByText('7% above target')).toHaveClass('bg-success-bg', 'text-success-fg');
    expect(screen.getByText('This month')).toBeInTheDocument();
    expect((await axe(container)).violations).toEqual([]);
  });

  it('[REQ-076] a stat card with only a label and a value shows no chip and no unit', () => {
    render(<StatCard label="Deals" value="41" />);
    expect(screen.getByText('41').children).toHaveLength(0);
    expect(screen.getByText('Deals')).toBeInTheDocument();
  });
});
