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

/** One part of a record: a heading and its "label | value" lines. */
export default function RecordTable({ section }: { section: RecordSection }) {
  return (
    <div>
      {section.heading && <h3 className="text-base font-bold text-primary">{section.heading}</h3>}
      {section.columns ? <Compare columns={section.columns} lines={section.lines} /> : <Rows lines={section.lines} />}
    </div>
  );
}
