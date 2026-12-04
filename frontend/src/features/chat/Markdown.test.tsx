import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { Markdown } from './Markdown';
import { MessageItem } from './MessageItem';

const answer = [
  '# Title',
  '## Sub',
  '### Small',
  'Some **bold** text and `inline`.',
  '- one\n- two',
  '1. first',
  '> quote',
  '| Team | Hours |\n| --- | --- |\n| Alpha | 120 |',
  '```\nselect 1\n```',
].join('\n\n');

describe('Markdown', () => {
  it('[REQ-035] renders a list, a table with headers, bold text and a code block', () => {
    const { container } = render(<Markdown>{answer}</Markdown>);
    expect(screen.getAllByRole('list')[0].tagName).toBe('UL');
    expect(screen.getByRole('columnheader', { name: 'Team' })).toBeInTheDocument();
    expect(screen.getByRole('cell', { name: '120' })).toBeInTheDocument();
    expect(screen.getByText('bold').tagName).toBe('STRONG');
    const block = container.querySelector('pre code');
    expect(block).toHaveTextContent('select 1');
    expect(block?.className).toContain('font-mono');
  });

  it('[REQ-035] renders headings one level smaller than the markdown levels', () => {
    render(<Markdown>{answer}</Markdown>);
    expect(screen.getByRole('heading', { name: 'Title', level: 3 })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Sub', level: 4 })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Small', level: 5 })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { level: 1 })).toBeNull();
  });

  it('[REQ-069] renders no raw HTML, script, event handler or javascript link', () => {
    const { container } = render(
      <Markdown>
        {
          '<img src=x onerror=alert(1)>\n\n<script>alert(1)</script>\n\n[bad](javascript:alert(1)) [data](data:text/html,x)'
        }
      </Markdown>,
    );
    expect(container.querySelector('script, img')).toBeNull();
    expect(container.innerHTML).not.toMatch(/onerror|javascript:|data:text/i);
    expect(container.querySelector('a')).toBeNull();
    expect(screen.getByText('bad')).toBeInTheDocument();
  });

  it('[REQ-069] renders a Markdown image as its alt text, never an img', () => {
    const { container } = render(
      <Markdown>{'![chart](https://evil.test/p.png?d=secret)\n\n![x](data:image/png;base64,AAAA)'}</Markdown>,
    );
    expect(container.querySelector('img')).toBeNull();
    expect(screen.getByText('chart')).toBeInTheDocument();
    expect(container.innerHTML).not.toMatch(/evil.test/);
  });

  it('[REQ-069] keeps the link around an image and labels it with the alt text', () => {
    const { container } = render(<Markdown>{'[![logo](https://evil.test/x.png)](https://example.test/page)'}</Markdown>);
    const link = screen.getByRole('link', { name: 'logo' });
    expect(link).toHaveAttribute('href', 'https://example.test/page');
    expect(link).toHaveAttribute('target', '_blank');
    expect(link).toHaveAttribute('rel', 'noopener noreferrer');
    expect(container.querySelector('img')).toBeNull();
  });

  it('[REQ-069] opens safe links in a new tab with noopener', () => {
    render(<Markdown>{'[docs](https://example.test/a) [mail](mailto:a@example.test)'}</Markdown>);
    const link = screen.getByRole('link', { name: 'docs' });
    expect(link).toHaveAttribute('href', 'https://example.test/a');
    expect(link).toHaveAttribute('target', '_blank');
    expect(link).toHaveAttribute('rel', 'noopener noreferrer');
    expect(screen.getByRole('link', { name: 'mail' })).toHaveAttribute('href', 'mailto:a@example.test');
  });
});

const base = {
  role: 'assistant',
  steps: [],
  widgets: [],
  sources: undefined,
  error: undefined,
};
const item = (message: object, busy = false) => (
  <ul>
    <MessageItem message={message as never} busy={busy} />
  </ul>
);

describe('MessageItem answer', () => {
  it('[REQ-035] copies the raw text of a finished answer', async () => {
    const user = userEvent.setup();
    const writeText = vi.spyOn(navigator.clipboard, 'writeText').mockResolvedValue();
    render(item({ ...base, text: '- item **x**' }));
    await user.click(screen.getByRole('button', { name: 'Copy answer' }));
    expect(writeText).toHaveBeenCalledWith('- item **x**');
  });

  it('[REQ-035] shows no copy button while the answer streams, and keeps user text plain', () => {
    const { rerender } = render(item({ ...base, text: 'partial' }, true));
    expect(screen.queryByRole('button', { name: 'Copy answer' })).toBeNull();
    rerender(item({ role: 'user', text: '- not a list' }));
    expect(screen.getByText('- not a list').tagName).toBe('P');
  });
});
