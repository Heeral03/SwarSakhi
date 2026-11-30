import { useCallback, useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import Button from '../components/Button';
import Choices from '../components/Choices';
import CopyButton from '../components/CopyButton';
import DemoNotice from '../components/DemoNotice';
import PageHeader from '../components/PageHeader';
import PersonCard from '../components/PersonCard';
import { api } from '../lib/api';
import { formatDate, formatMonth, monthsBack } from '../lib/format';
import { t } from '../lib/i18n';
import { motherTitle } from '../lib/register';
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

function Failed({ text, onRetry }: { text: string; onRetry: () => void }) {
  return (
    <div className="mt-2 space-y-3">
      <p role="alert">{text}</p>
      <Button variant="secondary" onClick={onRetry}>{t('retry')}</Button>
    </div>
  );
}

/** The month's visits, each ready to open and copy, then the month's counts. */
export default function Report() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const [back, setBack] = useState<'0' | '1'>(params.get('month') === 'last' ? '1' : '0');
  const month = monthsBack(Number(back));
  const loadCounts = useCallback(() => api.monthly(month), [month]);
  const loadVisits = useCallback(() => api.reportVisits(month), [month]);
  const counts = useLoad(loadCounts);
  const visits = useLoad(loadVisits);
  useEffect(() => window.scrollTo(0, 0), []);
  // Right after a switch the old month's reply is still here for one frame: never show it.
  const summary = counts.data?.month === month ? counts.data : null;

  return (
    <main className="lg:max-w-none">
      <PageHeader title={t('menu.report')} backTo="/" />
      <DemoNotice />
      <Choices
        options={[{ value: '0', label: t('report.thisMonth') }, { value: '1', label: t('report.lastMonth') }]}
        picked={back}
        onPick={(next) => {
          setBack(next);
          setParams(next === '1' ? { month: 'last' } : {}, { replace: true });
        }}
      />
      <p className="mt-2 font-bold text-primary">{formatMonth(month)}</p>

      <div className="lg:grid lg:grid-cols-2 lg:items-start lg:gap-8">
      <div>
      <h2 className="mt-3">{t('report.visitsTitle')}</h2>
      <p className="text-small text-muted">{t('report.visitsHint')}</p>
      {!visits.data && !visits.failed && <p className="text-muted">{t('loading')}</p>}
      {visits.failed && <Failed text={t('report.visitsError')} onRetry={visits.reload} />}
      {visits.data?.length === 0 && <p className="mt-2 text-muted">{t('report.noVisits')}</p>}
      <ul aria-label={t('report.visitsTitle')} className="mt-2 space-y-3">
        {visits.data?.map((visit) => (
          <li key={visit.visit_id}>
            <PersonCard
              name={motherTitle(visit)}
              onClick={() =>
                navigate(`/record/visit/${visit.visit_id}`, { state: { backTo: back === '1' ? '/report?month=last' : '/report' } })
              }
            >
              <span className="block text-small text-muted">
                {t('profile.visitRow', { day: visit.visit_day, date: formatDate(visit.saved_on) })}
              </span>
            </PersonCard>
          </li>
        ))}
      </ul>

      </div>
      <div>
      <h2 className="mt-6 lg:mt-3">{t('report.title')}</h2>
      {!summary && !counts.failed && <p className="text-muted">{t('loading')}</p>}
      {counts.failed && <Failed text={t('report.loadError')} onRetry={counts.reload} />}
      {summary && (
        <>
          <ul aria-label={t('report.title')} className="mt-2 divide-y divide-border rounded-card border border-border bg-surface shadow-card">
            {figures(summary).map(([count, label]) => (
              <li key={label} className="flex items-center gap-3 px-3 py-2">
                <span data-testid="count" className="min-w-[3ch] shrink-0 text-center text-[28px] font-bold leading-normal text-primary">
                  {count}
                </span>
                <span data-testid="label" className="min-w-0 break-words text-small">{label}</span>
              </li>
            ))}
          </ul>
          <div className="mt-3">
            <CopyButton text={plainText(summary)} label={t('report.copyCounts')} variant="secondary" />
          </div>
        </>
      )}
      <p className="mt-3 text-center text-small text-muted">{t('report.notOfficial')}</p>
      </div>
      </div>
    </main>
  );
}
