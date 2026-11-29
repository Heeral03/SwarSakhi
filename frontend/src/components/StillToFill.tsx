import { CircleAlert, CircleCheck } from 'lucide-react';
import { useId } from 'react';
import { useNavigate } from 'react-router-dom';
import { t } from '../lib/i18n';
import type { VisitRecords } from '../lib/types';
import Button from './Button';

/** Things to look at, then card 2: how many form questions are left. */
export default function StillToFill({ visitId, records }: { visitId: number; records: VisitRecords }) {
  const navigate = useNavigate();
  const heading = useId();
  const short = records.ask_now.length;
  const left = records.still_to_fill.length;
  const open = (all: boolean) => navigate(`/visit/${visitId}/questions${all ? '?all=1' : ''}`);

  return (
    <>
      {records.checks.map((line) => (
        <p key={line} role="alert" className="mt-3 flex gap-2 rounded-card border border-attention bg-attention-bg p-3 text-attention-text">
          <CircleAlert aria-hidden="true" size={22} className="mt-1 shrink-0" />
          <span className="min-w-0 break-words">{line}</span>
        </p>
      ))}
      <section aria-labelledby={heading} className="mt-3 rounded-card border border-border bg-surface px-3 py-2 shadow-card">
        <h2 id={heading} className="text-base font-bold text-primary">{t('left.title')}</h2>
        {left === 0 ? (
          <p className="flex items-center gap-2 py-1 font-semibold text-primary">
            <CircleCheck aria-hidden="true" size={20} className="shrink-0" />
            {t('left.done')}
          </p>
        ) : (
          <p className="py-1 text-heading-md font-bold">
            {short > 0
              ? t(short === 1 ? 'left.one' : 'left.count', { count: short })
              : t(left === 1 ? 'left.moreOne' : 'left.more', { count: left })}
          </p>
        )}
        {short > 0 && <Button variant="secondary" className="min-h-[56px]" onClick={() => open(false)}>{t('left.answer')}</Button>}
        {/* Also the way to change an answer given earlier. */}
        {records.questions.length > 0 && (
          <button type="button" onClick={() => open(true)} className="mt-2 min-h-tap w-full rounded-card font-semibold text-primary underline">
            {t('left.all')}
          </button>
        )}
      </section>
    </>
  );
}
