import { useFreshness, type SourceFreshness } from '@/api/freshness';
import { strings } from '@/strings';

function lastSync(item: SourceFreshness) {
  return item.lastSuccessAt ? new Date(item.lastSuccessAt).toLocaleString() : strings.freshnessNever;
}

// Header indicator (REQ-013): last successful sync per source; a warning carries text and an icon, not only color.
export function FreshnessIndicator() {
  const { data, isError } = useFreshness();
  if (isError) return <span role="status">{strings.freshnessLoadFailed}</span>;
  if (!Array.isArray(data) || data.length === 0) return null;
  return (
    <section aria-label={strings.freshnessLabel}>
      <ul className="flex flex-wrap justify-end gap-x-4 gap-y-1 text-caption">
        {data.map((item) => {
          const warn = item.status !== 'ok';
          return (
            <li key={item.source} className={warn ? 'font-medium text-error-fg' : 'text-text-secondary'}>
              <span className="capitalize">{item.source}</span>: {lastSync(item)}
              {warn && (
                <span>
                  {' '}
                  <span aria-hidden="true">&#9888;</span> {strings.freshnessWarning}: {item.message}
                </span>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
