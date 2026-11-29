import { ChevronDown } from 'lucide-react';
import { useId, useState, type ReactNode } from 'react';
import { t } from '../lib/i18n';
import type { RecordBlock } from '../lib/types';
import CopyButton from './CopyButton';

/** Lines left for her to write herself: shown grey, so the filled ones stand out. */
const BLANK = ['(हाथ से भरो)', '(इस दिन फॉर्म में नहीं)'];

/** The text, one ruled line at a time. Each keeps its own line break, so what is on screen is
    character for character what gets copied. */
function Lines({ text }: { text: string }) {
  const lines = text.split('\n');
  return (
    <p data-testid="record-text" className="select-text divide-y divide-border [overflow-wrap:anywhere]">
      {lines.map((line, index) => (
        <span
          key={index}
          className={`block whitespace-pre-wrap py-1.5 ${BLANK.some((end) => line.endsWith(end)) ? 'text-muted' : ''}`}
        >
          {index < lines.length - 1 ? `${line}\n` : line}
        </span>
      ))}
    </p>
  );
}

interface RecordCardProps {
  record: RecordBlock;
  /** The field labels behind `record.sources`. */
  sources: string[];
  /** A way on to an existing screen, shown when the card is open. */
  children?: ReactNode;
}

/** One of the five records. Closed it shows only its name and whether it is ready or a draft. */
export default function RecordCard({ record, sources, children }: RecordCardProps) {
  const [open, setOpen] = useState(false);
  const body = useId();
  const draft = record.status === 'draft';
  return (
    <section aria-label={record.title_hi} className="rounded-card border border-border bg-surface shadow-card">
      <h2 className="text-base">
        <button
          type="button"
          aria-expanded={open}
          aria-controls={body}
          onClick={() => setOpen(!open)}
          className="flex min-h-[64px] w-full items-center gap-2 px-4 py-2 text-left font-semibold"
        >
          <span className="min-w-0 flex-1 break-words">{record.title_hi}</span>
          <span
            className={`shrink-0 rounded-full px-3 py-0.5 text-small ${
              draft ? 'border border-dashed border-muted text-muted' : 'bg-soft text-primary'
            }`}
          >
            {t(draft ? 'five.draft' : 'five.ready')}
          </span>
          <ChevronDown aria-hidden="true" size={22} className={`shrink-0 text-primary ${open ? 'rotate-180' : ''}`} />
        </button>
      </h2>
      {open && (
        <div id={body} className="space-y-3 border-t border-border px-4 py-3">
          {record.note_hi && <p className="text-small text-muted">{record.note_hi}</p>}
          {record.text ? (
            <Lines text={record.text} />
          ) : (
            <p className="text-muted">{t('five.empty')}</p>
          )}
          {record.copyable && record.text && (
            <CopyButton variant="secondary" text={record.text} label={t('copy')} name={`${t('copy')}: ${record.title_hi}`} />
          )}
          {children}
          <p className="text-small text-muted">
            {t('five.source')}
            {sources.length > 0 && `: ${sources.join(', ')}`}
          </p>
        </div>
      )}
    </section>
  );
}
