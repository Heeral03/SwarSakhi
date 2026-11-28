import { useCallback, useEffect, useState } from 'react';
import Button from '../components/Button';
import Choices from '../components/Choices';
import CopyButton from '../components/CopyButton';
import DemoNotice from '../components/DemoNotice';
import PageHeader from '../components/PageHeader';
import { api } from '../lib/api';
import { formatDate, formatMonth, monthsBack } from '../lib/format';
import { t } from '../lib/i18n';
import type { MonthlySummary } from '../lib/types';
import { useLoad } from '../lib/useLoad';

/** The five counts with their labels, in order. Counts only: nothing is judged or advised. */
function figures(summary: MonthlySummary): [number, string][] {
  return [
    [summary.visits_done, t('report.visitsDone')],
    // This one is about today, whichever month is shown.
    [summary.overdue_now, t('report.overdue', { date: formatDate(summary.as_of) })],
    [summary.babies_visited, t('report.babies')],
    [summary.danger_sign_present, t('report.danger')],
    [summary.with_not_taken, t('report.notTaken')],
  ];
}

function plainText(summary: MonthlySummary): string {
  return [
    t('report.copyTitle', { month: formatMonth(summary.month) }),
    ...figures(summary).map(([count, label]) => `${label}: ${count}`),
    t('report.notOfficial'), // travels with the text wherever it is pasted
  ].join('\n');
}

export default function Report() {
  const [back, setBack] = useState<'0' | '1'>('0');
  const month = monthsBack(Number(back));
  const load = useCallback(() => api.monthly(month), [month]);
  const { data, failed, reload } = useLoad(load);
  useEffect(() => window.scrollTo(0, 0), []);
  // Right after a switch the old month's reply is still here for one frame: never show it.
  const summary = data?.month === month ? data : null;

  return (
    <main>
      <PageHeader title={t('report.title')} />
      <DemoNotice />
      <Choices
        options={[{ value: '0', label: t('report.thisMonth') }, { value: '1', label: t('report.lastMonth') }]}
        picked={back}
        onPick={setBack}
      />
      <h2 className="mt-3">{formatMonth(month)}</h2>
      {!summary && !failed && <p className="text-muted">{t('loading')}</p>}
      {failed && (
        <div className="mt-2 space-y-3">
          <p role="alert">{t('report.loadError')}</p>
          <Button variant="secondary" onClick={reload}>{t('retry')}</Button>
        </div>
      )}
      {summary && (
        <>
          <ul aria-label={t('report.title')} className="mt-2 space-y-2">
            {figures(summary).map(([count, label]) => (
              <li key={label} className="flex items-center gap-3 rounded-card border border-border bg-surface px-3 py-2">
                <span data-testid="count" className="min-w-[3ch] shrink-0 text-center text-[32px] font-bold leading-normal">
                  {count}
                </span>
                <span data-testid="label" className="min-w-0 break-words">{label}</span>
              </li>
            ))}
          </ul>
          <div className="mt-3">
            <CopyButton text={plainText(summary)} label={t('copy')} />
          </div>
        </>
      )}
      <p className="mt-3 text-center text-small text-muted">{t('report.notOfficial')}</p>
    </main>
  );
}
