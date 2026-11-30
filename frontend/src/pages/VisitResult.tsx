import { ChevronDown, CircleCheck } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import Button from '../components/Button';
import CopyButton from '../components/CopyButton';
import DemoNotice from '../components/DemoNotice';
import PdfButton from '../components/PdfButton';
import RecordCard from '../components/RecordCard';
import StillToFill from '../components/StillToFill';
import SummaryCard from '../components/SummaryCard';
import { api } from '../lib/api';
import { useDraft } from '../lib/draft';
import { formatFullDate } from '../lib/format';
import { getLang, t } from '../lib/i18n';
import { babyName, motherTitle } from '../lib/register';
import type { RecordBlock } from '../lib/types';
import { useLoad } from '../lib/useLoad';

const link = 'flex min-h-tap items-center justify-center rounded-card text-center font-semibold text-primary underline';

/** The other records, behind one quiet row. */
function MoreRecords({ records }: { records: RecordBlock[] }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="mt-4">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="flex min-h-[56px] w-full items-center justify-between gap-2 border-y border-border px-1 text-left font-semibold text-primary"
      >
        <span className="min-w-0">{t('result.moreRecords', { count: records.length })}</span>
        <ChevronDown aria-hidden="true" size={22} className={`shrink-0 ${open ? 'rotate-180' : ''}`} />
      </button>
      {open && (
        <div className="mt-2 space-y-2">
          {records.map((record) => (
            <RecordCard key={record.key} record={record}>
              {record.link && <Link className={link} to={record.link}>{t('five.openBaby')}</Link>}
            </RecordCard>
          ))}
        </div>
      )}
    </div>
  );
}

/** After Save: what she said, then the form to download. */
export default function VisitResult() {
  const visitId = Number(useParams().visitId);
  const navigate = useNavigate();
  const { clear } = useDraft();
  const loadVisit = useCallback(() => api.visit(visitId), [visitId]);
  // The language switch redraws the screen, so this is read again in the new language.
  const loadRecords = useCallback(() => api.visitRecords(visitId, getLang()), [visitId]);
  const visit = useLoad(loadVisit);
  const records = useLoad(loadRecords);
  const houses = useLoad(api.households);

  // The visit is stored. Dropping the draft here (not on Review) avoids a redirect to Recap.
  useEffect(() => {
    clear();
    window.scrollTo(0, 0);
  }, [clear]);

  const data = visit.data;
  const found = records.data;
  const next = data && houses.data?.find(
    (house) => house.id !== data.household_id && (house.due_state === 'overdue' || house.due_state === 'due'),
  );
  const failed = visit.failed || records.failed;

  return (
    <main className="lg:max-w-[960px]">
      <header>
        {found && <p className="text-small text-muted">{formatFullDate(found.saved_on)}</p>}
        {data && <h1 className="break-words">{babyName(data)}</h1>}
        <p className="mt-1 flex items-center gap-2 font-semibold text-primary">
          <CircleCheck aria-hidden="true" size={22} className="shrink-0" />
          {data ? t('result.saved', { day: data.visit_day }) : t('saved.banner')}
        </p>
      </header>
      <DemoNotice />

      {failed && (
        <div className="mt-3 space-y-3">
          <p role="alert">{t('five.loadError')}</p>
          <Button variant="secondary" onClick={() => { visit.reload(); records.reload(); }}>{t('retry')}</Button>
        </div>
      )}
      {!failed && !(data && found) && <p className="mt-3 text-muted">{t('loading')}</p>}
      {!failed && data && found && (
        <div className="lg:grid lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] lg:grid-rows-[auto_1fr] lg:items-start lg:gap-x-6">
          <div className="lg:col-start-1 lg:row-start-1">
          <SummaryCard summary={found.summary} />
          </div>
          <div className="lg:col-start-2 lg:row-span-2 lg:row-start-1">
          <StillToFill visitId={visitId} records={found} />
          <div className="mt-4 space-y-3">
            <PdfButton householdId={data.household_id} variant="primary" />
            <CopyButton variant="secondary" text={found.summary.text} label={t('result.copySummary')} />
          </div>
          </div>
          <div className="lg:col-start-1 lg:row-start-2">
          <MoreRecords records={found.blocks} />
          </div>
        </div>
      )}

      <div className="mt-5 space-y-3 lg:grid lg:grid-cols-2 lg:gap-4 lg:space-y-0">
        {next && (
          <Button variant="secondary" className="min-h-[56px] break-words" onClick={() => navigate(`/visit/${next.id}`)}>
            {t('five.nextHouse', { name: motherTitle(next) })}
          </Button>
        )}
        <Button variant="secondary" className="min-h-[56px]" onClick={() => navigate('/today')}>
          {t('five.backToday')}
        </Button>
      </div>
    </main>
  );
}
