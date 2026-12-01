import { render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { axe } from 'jest-axe';
import { FreshnessIndicator } from './FreshnessIndicator';

function stub(body: unknown, status = 200) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => ({ ok: status < 400, status, json: async () => body })),
  );
}

function renderIndicator() {
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <FreshnessIndicator />
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('FreshnessIndicator', () => {
  it('[REQ-013] shows the last sync time per source and no warning when current', async () => {
    stub([{ source: 'moco', lastSuccessAt: '2026-02-01T10:00:00Z', status: 'ok', message: 'Data is current.' }]);
    renderIndicator();
    expect(await screen.findByText(/moco/)).toBeInTheDocument();
    expect(screen.queryByText(/Warning/)).not.toBeInTheDocument();
  });

  it('[REQ-013] shows a text warning, not only color, for a source synced 70 minutes ago', async () => {
    stub([
      {
        source: 'jira',
        lastSuccessAt: '2026-02-01T10:50:00Z',
        status: 'stale',
        message: 'The last successful sync is 70 minutes old.',
      },
    ]);
    renderIndicator();
    expect(await screen.findByText(/Warning: The last successful sync is 70 minutes old\./)).toBeInTheDocument();
  });

  it('[REQ-013] warns for a failed source and says "never synced" without a time', async () => {
    stub([{ source: 'github', lastSuccessAt: null, status: 'failed', message: 'The last sync failed.' }]);
    renderIndicator();
    expect(await screen.findByText(/never synced/)).toBeInTheDocument();
    expect(screen.getByText(/Warning: The last sync failed\./)).toBeInTheDocument();
  });

  it('[REQ-013] shows a status text when the sync status cannot load', async () => {
    stub({}, 500);
    renderIndicator();
    expect(await screen.findByRole('status')).toHaveTextContent('Could not load the sync status.');
  });

  it('[REQ-076] has no accessibility violation with a warning shown', async () => {
    stub([{ source: 'moco', lastSuccessAt: null, status: 'stale', message: 'Old.' }]);
    const { container } = renderIndicator();
    await screen.findByText(/Warning/);
    expect((await axe(container)).violations).toEqual([]);
  });
});
