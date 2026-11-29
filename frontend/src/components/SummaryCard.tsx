import { useId } from 'react';
import type { SummaryCard as Summary } from '../lib/types';

/** Card 1: what she said, label on the left, the answer on the right with her words under it. */
export default function SummaryCard({ summary }: { summary: Summary }) {
  const heading = useId();
  return (
    <section aria-labelledby={heading} className="mt-3 rounded-card border border-border bg-surface px-3 py-2 shadow-card">
      <h2 id={heading} className="text-base font-bold text-primary">{summary.title}</h2>
      <dl data-testid="summary" className="select-text divide-y divide-border">
        {summary.lines.map((line) => (
          <div key={line.label} className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-3 py-2 [overflow-wrap:anywhere]">
            <dt className="text-small text-muted">{line.label}</dt>
            <dd className="min-w-0">
              {line.value && <span className={`block ${line.blank ? 'text-muted' : 'font-semibold'}`}>{line.value}</span>}
              {line.words && <span className="block text-small text-muted">{line.words}</span>}
            </dd>
          </div>
        ))}
      </dl>
      {summary.more_note && <p className="border-t border-border pt-2 text-small text-muted">{summary.more_note}</p>}
    </section>
  );
}
