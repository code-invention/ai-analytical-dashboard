import { render, screen } from '@testing-library/react';
import { Confidence, SourceTag } from './SourceTag';

it('[REQ-076] a source tag shows the name; the product mark is decoration and an unknown source has none', () => {
  const { container } = render(
    <>
      <SourceTag source="hubspot" name="HubSpot" />
      <SourceTag source="entra" name="Entra ID" />
    </>,
  );
  expect(screen.getByText('HubSpot').querySelector('img')).toHaveAttribute('alt', '');
  expect(screen.getByText('Entra ID').querySelector('img')).toBeNull();
  expect(container.querySelectorAll('img')).toHaveLength(1);
});

it('[REQ-076] the confidence shows as text; the bar is decoration and its colour follows the value', () => {
  const { container } = render(
    <>
      <Confidence value={0.94} text="94%" />
      <Confidence value={0.71} text="71%" />
      <Confidence value={0.4} text="40%" />
    </>,
  );
  expect(screen.getByText('94%')).toBeInTheDocument();
  const fills = [...container.querySelectorAll('[aria-hidden="true"] > span')];
  expect(fills.map((f) => f.className.match(/bg-[\w-]+/)?.[0])).toEqual(['bg-success', 'bg-action-primary', 'bg-warning']);
});
