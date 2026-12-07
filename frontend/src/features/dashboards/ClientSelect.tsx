import { useId, useState, type KeyboardEvent } from 'react';
import { useClientList, type ClientSummary } from '@/features/client360/api';
import { filterStrings as s } from './strings';

interface Props {
  selected: ClientSummary[];
  onChange: (next: ClientSummary[]) => void;
}

// Multi-select combobox (ARIA 1.2 pattern): type to search, arrows move, Enter picks, Esc closes.
export function ClientSelect({ selected, onChange }: Props) {
  const id = useId();
  const listId = `${id}-list`;
  const clients = useClientList('');
  const [text, setText] = useState('');
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);

  const options = (clients.data ?? []).filter((c) => c.name.toLowerCase().includes(text.trim().toLowerCase()));
  const isPicked = (c: ClientSummary) => selected.some((p) => p.id === c.id);
  const toggle = (c: ClientSummary) => onChange(isPicked(c) ? selected.filter((p) => p.id !== c.id) : [...selected, c]);

  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      setOpen(true);
      const step = e.key === 'ArrowDown' ? 1 : -1;
      setActive((i) => (options.length ? (i + step + options.length) % options.length : 0));
    } else if (e.key === 'Enter' && open) {
      // Enter picks inside the list; it must not submit the filter form.
      e.preventDefault();
      const option = options[active];
      if (option) toggle(option);
    } else if (e.key === 'Escape' && open) {
      e.preventDefault();
      setOpen(false);
    } else if (e.key === 'Backspace' && !text && selected.length) {
      onChange(selected.slice(0, -1));
    }
  };

  return (
    <div className="min-w-64 flex-1">
      <label htmlFor={`${id}-input`}>{s.clients}</label>
      <div className="relative">
        <input
          id={`${id}-input`}
          role="combobox"
          aria-expanded={open}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={open && options[active] ? `${id}-opt-${options[active].id}` : undefined}
          aria-describedby={`${id}-hint`}
          autoComplete="off"
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setActive(0);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => setOpen(false)}
          onKeyDown={onKeyDown}
          className="mt-1 block h-9 w-full rounded-md border border-border-control bg-bg-surface px-3"
        />
        <ul
          id={listId}
          role="listbox"
          aria-label={s.clients}
          aria-multiselectable="true"
          hidden={!open}
          className="absolute z-10 mt-1 max-h-60 w-full overflow-auto rounded-md border border-border-default bg-bg-surface shadow-md"
        >
          {options.map((c, i) => (
            <li
              key={c.id}
              id={`${id}-opt-${c.id}`}
              role="option"
              aria-selected={isPicked(c)}
              // mousedown keeps focus in the input; a click would blur it and close the list first.
              onMouseDown={(e) => {
                e.preventDefault();
                toggle(c);
              }}
              className={`cursor-pointer px-3 py-2 ${i === active ? 'bg-bg-subtle' : ''}`}
            >
              {isPicked(c) ? '\u2713 ' : ''}
              {c.name}
            </li>
          ))}
        </ul>
      </div>
      <p id={`${id}-hint`} className="mt-1 text-caption text-text-muted">
        {clients.isPending
          ? s.clientsLoading
          : clients.isError
            ? null
            : clients.data?.length
              ? s.clientsHint
              : s.clientsNone}
      </p>
      {clients.isError && (
        <p role="alert" className="mt-1 text-error-fg">
          {s.clientsError}
        </p>
      )}
      {open && !!text && !options.length && !clients.isPending && !clients.isError && (
        <p className="mt-1 text-caption text-text-muted">{s.clientsNone}</p>
      )}
      <ul aria-label={s.clientsSelected} className="mt-2 flex flex-wrap gap-2">
        {selected.map((c) => (
          <li
            key={c.id}
            className="inline-flex items-center gap-1 rounded-xs border border-border-default bg-bg-subtle px-2 text-caption"
          >
            {c.name}
            <button
              type="button"
              aria-label={s.removeClient(c.name)}
              onClick={() => toggle(c)}
              className="rounded-xs px-1 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-1"
            >
              {'\u00d7'}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
