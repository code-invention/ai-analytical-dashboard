import { useEffect, useRef, useState } from 'react';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { Dialog } from './dialog';
import { Stepper } from './stepper';
import { ToastProvider, useToast } from './toast';

// jsdom has no showModal and close; the real one moves the focus into the dialog.
beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function showModal() {
    this.setAttribute('open', '');
    this.querySelector<HTMLElement>('button')?.focus();
  };
  HTMLDialogElement.prototype.close = function close() {
    this.removeAttribute('open');
  };
});

afterEach(() => vi.useRealTimers());

function DialogHarness({ onRequestClose }: { onRequestClose?: () => void }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button onClick={() => setOpen(true)}>Open</button>
      <Dialog
        open={open}
        title="Connect source"
        footer={<button>Next</button>}
        onRequestClose={() => {
          onRequestClose?.();
          setOpen(false);
        }}
      >
        <p>Body text</p>
      </Dialog>
    </>
  );
}

describe('Dialog', () => {
  it('[REQ-076] a body that scrolls is a tab stop only while it holds no control, also when the content changes alone', async () => {
    // jsdom has no layout: every element reports a content that is higher than its box.
    const scroll = vi.spyOn(Element.prototype, 'scrollHeight', 'get').mockReturnValue(500);
    const client = vi.spyOn(Element.prototype, 'clientHeight', 'get').mockReturnValue(100);
    let showControl: (value: boolean) => void = () => {};
    // The content changes its own state, as a step of a flow does: the dialog does not render again.
    function Content() {
      const [control, setControl] = useState(false);
      useEffect(() => {
        showControl = setControl;
      }, []);
      return control ? <button>More</button> : <p>Long text</p>;
    }
    render(
      <Dialog open title="Long dialog" onRequestClose={() => {}}>
        <Content />
      </Dialog>,
    );
    const body = screen.getByText('Long text').parentElement as HTMLElement;
    expect(body).toHaveAttribute('tabindex', '0');
    expect(screen.getByRole('group', { name: 'Long dialog' })).toBe(body);
    act(() => showControl(true));
    await waitFor(() => expect(body).not.toHaveAttribute('tabindex'));
    expect(body).not.toHaveAttribute('role');
    expect(body).not.toHaveAttribute('aria-labelledby');
    act(() => showControl(false));
    await waitFor(() => expect(body).toHaveAttribute('tabindex', '0'));
    scroll.mockRestore();
    client.mockRestore();
  });

  it('[REQ-076] Escape calls onRequestClose and the focus returns to the opener', async () => {
    const onRequestClose = vi.fn();
    const user = userEvent.setup();
    render(<DialogHarness onRequestClose={onRequestClose} />);
    const opener = screen.getByRole('button', { name: 'Open' });
    await user.click(opener);
    const dialog = screen.getByRole('dialog', { name: 'Connect source' });
    expect(dialog).toHaveAttribute('open');
    await user.keyboard('{Escape}');
    expect(onRequestClose).toHaveBeenCalledTimes(1);
    expect(dialog).not.toHaveAttribute('open');
    expect(opener).toHaveFocus();
  });

  it('[REQ-076] the close button calls onRequestClose and the caller can keep the dialog open', async () => {
    const onRequestClose = vi.fn();
    render(
      <Dialog open title="Confirm" onRequestClose={onRequestClose}>
        x
      </Dialog>,
    );
    fireEvent.click(screen.getByRole('button', { name: 'Close' }));
    expect(onRequestClose).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('dialog', { name: 'Confirm' })).toHaveAttribute('open');
  });

  it('[REQ-076] a native cancel event (Escape with the focus on the page) calls onRequestClose and keeps the dialog open', () => {
    const onRequestClose = vi.fn();
    render(
      <Dialog open title="Confirm" onRequestClose={onRequestClose}>
        x
      </Dialog>,
    );
    const dialog = screen.getByRole('dialog', { name: 'Confirm' });
    expect(fireEvent(dialog, new Event('cancel', { cancelable: true }))).toBe(false);
    expect(onRequestClose).toHaveBeenCalledTimes(1);
    expect(dialog).toHaveAttribute('open');
  });

  it('[REQ-076] a native close while open is true tells the caller', () => {
    const onRequestClose = vi.fn();
    render(
      <Dialog open title="Confirm" onRequestClose={onRequestClose}>
        x
      </Dialog>,
    );
    fireEvent(screen.getByRole('dialog', { name: 'Confirm' }), new Event('close'));
    expect(onRequestClose).toHaveBeenCalledTimes(1);
  });

  it('[REQ-076] headingRef lets the caller move the focus to the title', () => {
    let heading: HTMLHeadingElement | null = null;
    render(
      <Dialog
        open
        title="Step heading"
        onRequestClose={() => {}}
        headingRef={(el) => {
          heading = el;
        }}
      >
        x
      </Dialog>,
    );
    act(() => heading?.focus());
    expect(screen.getByRole('heading', { name: 'Step heading' })).toHaveFocus();
  });

  it('[REQ-076] a dialog opens with the focus on the heading, not on the close button', async () => {
    render(<DialogHarness />);
    await userEvent.click(screen.getByRole('button', { name: 'Open' }));
    expect(screen.getByRole('heading', { name: 'Connect source' })).toHaveFocus();
  });

  it('[REQ-076] initialFocus moves the first focus to the control of the caller', async () => {
    function WithField() {
      const field = useRef<HTMLInputElement>(null);
      return (
        <Dialog open title="Rename" onRequestClose={() => {}} initialFocus={field}>
          <input ref={field} aria-label="Name" />
        </Dialog>
      );
    }
    render(<WithField />);
    expect(await screen.findByLabelText('Name')).toHaveFocus();
  });

  it('[REQ-076] the heading keeps the base focus ring for a keyboard user and the body scrolls between a fixed header and footer', () => {
    fireEvent.keyDown(document.body, { key: 'Enter' });
    render(
      <Dialog open title="Connect source" onRequestClose={() => {}} footer={<button>Next</button>}>
        <p>Body text</p>
      </Dialog>,
    );
    const heading = screen.getByRole('heading', { name: 'Connect source' });
    expect(heading).toHaveFocus();
    expect(heading.className).not.toContain('outline');
    const dialog = screen.getByRole('dialog');
    expect(dialog.className).toContain('max-h-[calc(100dvh-2rem)]');
    expect(screen.getByText('Body text').parentElement?.className).toContain('overflow-y-auto');
    expect(screen.getByRole('button', { name: 'Next' }).parentElement?.className).toContain('shrink-0');
  });

  // After a click the browser can draw the ring on the heading that a script focuses: the heading then looks like a field.
  it('[REQ-076] after a pointer input the focused heading shows no ring; the next key brings the ring back', () => {
    function Steps() {
      const heading = useRef<HTMLHeadingElement>(null);
      return (
        <Dialog open title="Connect source" onRequestClose={() => {}} headingRef={heading}>
          <button onClick={() => heading.current?.focus()}>Next step</button>
        </Dialog>
      );
    }
    fireEvent.pointerDown(document.body);
    render(<Steps />);
    const heading = screen.getByRole('heading', { name: 'Connect source' });
    expect(heading).toHaveFocus();
    expect(heading).toHaveClass('outline-none');
    // Enter on a button moves the focus to the heading of the next step: the ring shows.
    const next = screen.getByRole('button', { name: 'Next step' });
    next.focus();
    fireEvent.keyDown(next, { key: 'Enter' });
    fireEvent.click(next);
    expect(heading).toHaveFocus();
    expect(heading).not.toHaveClass('outline-none');
  });

  it('[REQ-076] an icon shows before the heading, the full name can be for screen readers only, and "lg" is wider', () => {
    render(
      <Dialog
        open
        size="lg"
        icon={<span data-testid="icon" />}
        title={
          <>
            <span aria-hidden="true">Connect MOCO</span>
            <span className="sr-only">Connect MOCO: Access</span>
          </>
        }
        onRequestClose={() => {}}
      >
        <p>Body</p>
      </Dialog>,
    );
    const dialog = screen.getByRole('dialog', { name: 'Connect MOCO: Access' });
    expect(screen.getByTestId('icon').nextElementSibling).toBe(screen.getByRole('heading', { name: 'Connect MOCO: Access' }));
    expect(dialog.className).toContain('w-[40rem]');
  });

  it('[REQ-076] an open dialog has no axe violations', async () => {
    const { container } = render(
      <Dialog open title="Connect source" onRequestClose={() => {}} footer={<button>Next</button>}>
        <p>Body</p>
      </Dialog>,
    );
    expect((await axe(container)).violations).toEqual([]);
  });
});

describe('Stepper', () => {
  const steps = ['Choose source', 'Enter access', 'Pick data', 'Review'];

  it('[REQ-089] step 2 of 4 shows the text and only step 2 has aria-current', () => {
    render(<Stepper steps={steps} current={2} />);
    expect(screen.getByText('Step 2 of 4: Enter access')).toBeInTheDocument();
    const items = screen.getAllByRole('listitem');
    expect(items).toHaveLength(4);
    expect(items.filter((li) => li.getAttribute('aria-current') === 'step')).toEqual([items[1]]);
    expect(items[0]).toHaveTextContent('done');
  });

  it('[REQ-089] the bar shows one segment per step, the text line, and the names for screen readers only', async () => {
    const { container } = render(<Stepper variant="bar" steps={steps} current={3} />);
    expect(screen.getByText('Step 3 of 4: Pick data')).toBeInTheDocument();
    const items = screen.getAllByRole('listitem');
    expect(items).toHaveLength(4);
    expect(items.filter((li) => li.getAttribute('aria-current') === 'step')).toEqual([items[2]]);
    expect(items.map((li) => li.textContent)).toEqual(['Choose source done', 'Enter access done', 'Pick data', 'Review']);
    expect(items.every((li) => li.querySelector('.sr-only'))).toBe(true);
    expect(items[0]).toHaveClass('bg-success');
    expect(items[2]).toHaveClass('bg-action-primary');
    expect(items[3]).toHaveClass('bg-bg-muted');
    expect((await axe(container)).violations).toEqual([]);
  });

  it('[REQ-076] the stepper has no axe violations', async () => {
    const { container } = render(<Stepper steps={steps} current={3} />);
    expect((await axe(container)).violations).toEqual([]);
  });
});

function ToastButtons() {
  const toast = useToast();
  return (
    <>
      <button onClick={() => toast.success('Saved')}>ok</button>
      <button onClick={() => toast.error('Failed')}>fail</button>
    </>
  );
}

describe('Toast', () => {
  it('[REQ-076] the two toast groups stay mounted, one each, with a name and no live role', () => {
    render(
      <ToastProvider>
        <ToastButtons />
      </ToastProvider>,
    );
    expect(screen.queryByRole('status')).not.toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    const notifications = screen.getByRole('group', { name: 'Notifications' });
    const alerts = screen.getByRole('group', { name: 'Alerts' });
    expect(notifications).toBeEmptyDOMElement();
    expect(alerts).toBeEmptyDOMElement();
    expect(notifications).toHaveAttribute('aria-live', 'polite');
    expect(alerts).toHaveAttribute('aria-live', 'assertive');
  });

  it('[REQ-076] an error toast is in the assertive group and stays until closed', () => {
    vi.useFakeTimers();
    render(
      <ToastProvider>
        <ToastButtons />
      </ToastProvider>,
    );
    fireEvent.click(screen.getByText('fail'));
    const alerts = screen.getByRole('group', { name: 'Alerts' });
    expect(alerts).toHaveTextContent('Failed');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    act(() => vi.advanceTimersByTime(60_000));
    expect(alerts).toHaveTextContent('Failed');
    fireEvent.click(screen.getByRole('button', { name: 'Close message' }));
    expect(screen.queryByText('Failed')).not.toBeInTheDocument();
    expect(alerts).toBeEmptyDOMElement();
  });

  it('[REQ-076] a success toast is in the polite group and hides after 8 s', () => {
    vi.useFakeTimers();
    render(
      <ToastProvider>
        <ToastButtons />
      </ToastProvider>,
    );
    fireEvent.click(screen.getByText('ok'));
    const notifications = screen.getByRole('group', { name: 'Notifications' });
    expect(notifications).toHaveTextContent('Saved');
    expect(screen.queryByRole('status')).not.toBeInTheDocument();
    act(() => vi.advanceTimersByTime(7_900));
    expect(screen.getByText('Saved')).toBeInTheDocument();
    act(() => vi.advanceTimersByTime(200));
    expect(screen.queryByText('Saved')).not.toBeInTheDocument();
    expect(notifications).toBeEmptyDOMElement();
  });

  it('[REQ-076] hover and focus pause the success timer, leaving resumes it', () => {
    vi.useFakeTimers();
    render(
      <ToastProvider>
        <ToastButtons />
      </ToastProvider>,
    );
    fireEvent.click(screen.getByText('ok'));
    const toast = screen.getByText('Saved').parentElement as HTMLElement;
    act(() => vi.advanceTimersByTime(5_000));
    fireEvent.mouseEnter(toast);
    act(() => vi.advanceTimersByTime(60_000));
    expect(toast).toBeInTheDocument();
    fireEvent.focus(toast);
    fireEvent.mouseLeave(toast);
    act(() => vi.advanceTimersByTime(60_000));
    expect(toast).toBeInTheDocument();
    fireEvent.blur(toast);
    act(() => vi.advanceTimersByTime(2_900));
    expect(toast).toBeInTheDocument();
    act(() => vi.advanceTimersByTime(200));
    expect(toast).not.toBeInTheDocument();
  });

  it('[REQ-076] the page keeps scroll padding below while a toast shows (2.4.11)', () => {
    vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockReturnValue(40);
    render(
      <ToastProvider>
        <ToastButtons />
      </ToastProvider>,
    );
    fireEvent.click(screen.getByText('fail'));
    expect(document.documentElement.style.scrollPaddingBottom).toBe('56px');
    fireEvent.click(screen.getByRole('button', { name: 'Close message' }));
    expect(document.documentElement.style.scrollPaddingBottom).toBe('');
    vi.restoreAllMocks();
  });

  it('[REQ-076] useToast outside the provider throws and toasts have no axe violations', async () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => {});
    expect(() => render(<ToastButtons />)).toThrow('useToast needs a ToastProvider');
    spy.mockRestore();
    const { container } = render(
      <ToastProvider>
        <ToastButtons />
      </ToastProvider>,
    );
    fireEvent.click(screen.getByText('fail'));
    expect((await axe(container)).violations).toEqual([]);
  });
});
