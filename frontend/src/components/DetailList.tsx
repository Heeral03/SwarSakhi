import { useId } from 'react';
import { t } from '../lib/i18n';

/**
 * Saved values, one labelled row each. A value left empty says "not written", so she can
 * check exactly what was kept.
 */
export default function DetailList({ title, rows }: { title: string; rows: [string, string][] }) {
  const heading = useId();
  return (
    <section aria-labelledby={heading} className="mt-4">
      <h2 id={heading}>{title}</h2>
      <dl className="mt-2 divide-y divide-border rounded-card border border-border bg-surface px-3 shadow-card">
        {rows.map(([label, value]) => (
          <div key={label} className="py-2">
            <dt className="text-small text-muted">{label}</dt>
            <dd className={`whitespace-pre-wrap break-words ${value ? 'font-bold' : 'text-muted'}`}>
              {value || t('saved.notWritten')}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
