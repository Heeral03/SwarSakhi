import { useState } from 'react';
import { t } from '../lib/i18n';
import type { RecordLine, RecordSection } from '../lib/types';

const label = 'min-w-0 text-small text-muted';

/** The app's answer, then her own words under their caption. */
function Value({ line }: { line: RecordLine }) {
  return (
    <>
      {line.value && <span className={`block ${line.blank ? 'text-muted' : 'font-semibold'}`}>{line.value}</span>}
      {line.words && (
        <>
          <span className="block text-small text-muted">{line.words_caption}</span>
          <span className="block">{line.words}</span>
        </>
      )}
    </>
  );
}

function Rows({ lines }: { lines: RecordLine[] }) {
  return (
    <dl className="divide-y divide-border">
      {lines.map((line) => (
        <div key={line.label} className="grid grid-cols-2 gap-3 py-2 [overflow-wrap:anywhere]">
          <dt className={label}>{line.label}</dt>
          <dd className="min-w-0"><Value line={line} /></dd>
        </div>
      ))}
    </dl>
  );
}

/** Two numbers a line, under two named columns. */
function Compare({ columns, lines }: { columns: string[]; lines: RecordLine[] }) {
  const grid = 'grid grid-cols-[minmax(0,1fr)_4.5rem_4.5rem] gap-2 py-2';
  return (
    <div className="divide-y divide-border">
      <div className={`${grid} text-center text-[14px] font-semibold leading-normal text-primary`}>
        <span />
        {columns.map((column) => <span key={column} data-testid="column" className="min-w-0">{column}</span>)}
      </div>
      <dl className="divide-y divide-border">
        {lines.map((line) => (
          <div key={line.label} className={`${grid} items-center`}>
            <dt className={`${label} [overflow-wrap:anywhere]`}>{line.label}</dt>
            {line.compare?.map((count, index) => (
              <dd key={columns[index]} aria-label={`${columns[index]}: ${count}`} className="text-center font-bold">{count}</dd>
            ))}
          </div>
        ))}
      </dl>
    </div>
  );
}

/** Rows she fills on paper: counted in one grey line, listed only when asked. */
function ByHand({ title, lines }: { title: string; lines: RecordLine[] }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="py-1">
      <div className="flex items-center justify-between gap-2">
        <p className="min-w-0 text-small text-muted">{title}</p>
        <button
          type="button"
          aria-expanded={open}
          aria-label={`${t(open ? 'five.hide' : 'five.show')}: ${title}`}
          onClick={() => setOpen(!open)}
          className="min-h-tap shrink-0 rounded-card px-3 text-small font-semibold text-primary underline"
        >
          {t(open ? 'five.hide' : 'five.show')}
        </button>
      </div>
      {open && (
        <ul className="space-y-1 pb-2 text-small text-muted">
          {lines.map((line) => <li key={line.label}>{line.label}</li>)}
        </ul>
      )}
    </div>
  );
}

/** One part of a record: a heading and its "label | value" lines. */
export default function RecordTable({ section }: { section: RecordSection }) {
  const shown = section.lines.filter((line) => !line.hand);
  return (
    <div>
      {section.heading && <h3 className="text-base font-bold text-primary">{section.heading}</h3>}
      {section.columns ? <Compare columns={section.columns} lines={shown} /> : shown.length > 0 && <Rows lines={shown} />}
      {section.hand_title && <ByHand title={section.hand_title} lines={section.lines.filter((line) => line.hand)} />}
    </div>
  );
}
