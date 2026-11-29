import { CircleCheck } from 'lucide-react';
import { useCallback, useEffect } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import Button from '../components/Button';
import DemoNotice from '../components/DemoNotice';
import PdfButton from '../components/PdfButton';
import RecordCard from '../components/RecordCard';
import StepBar from '../components/StepBar';
import { api } from '../lib/api';
import { useDraft } from '../lib/draft';
import { formatFullDate, localDay } from '../lib/format';
import { getLang, t } from '../lib/i18n';
import { babyName, motherTitle } from '../lib/register';
import { useLoad } from '../lib/useLoad';

const link = 'flex min-h-tap items-center justify-center rounded-card text-center font-semibold text-primary underline';

/** After Save: one visit, shown as the five records she would otherwise write by hand. */
export default function FiveRecords() {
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
  const day = data?.saved_at ? localDay(data.saved_at) : null;
  const next = data && houses.data?.find(
    (house) => house.id !== data.household_id && (house.due_state === 'overdue' || house.due_state === 'due'),
  );
  const failed = visit.failed || records.failed;

  return (
    <main>
      <StepBar at={3} />
      <p className="flex items-center gap-2 font-semibold text-primary">
        <CircleCheck aria-hidden="true" size={24} className="shrink-0" />
        {t('saved.banner')}
      </p>
      <h1 className="mt-1">{t('five.heading')}</h1>
      {data && (
        <p className="mt-1 break-words">
          {babyName(data)} · {t('home.visitDay', { day: data.visit_day })}
          {day && <> · <span className="whitespace-nowrap">{formatFullDate(day)}</span></>}
        </p>
      )}
      <DemoNotice />

      {failed && (
        <div className="mt-3 space-y-3">
          <p role="alert">{t('five.loadError')}</p>
          <Button variant="secondary" onClick={() => { visit.reload(); records.reload(); }}>{t('retry')}</Button>
        </div>
      )}
      {!failed && !(data && records.data) && <p className="mt-3 text-muted">{t('loading')}</p>}
      {!failed && data && (
        <div className="mt-3 space-y-2">
          {records.data?.blocks.map((record) => (
            <RecordCard key={record.key} record={record} startOpen={record.key === 'form_line'}>
              {record.key === 'form_line' && (
                <>
                  <PdfButton householdId={data.household_id} />
                  <Link className={link} to={`/record/visit/${visitId}`} state={{ backTo: `/visit/${visitId}/records` }}>
                    {t('five.fullCopy')}
                  </Link>
                </>
              )}
              {record.link && <Link className={link} to={record.link}>{t('five.openBaby')}</Link>}
            </RecordCard>
          ))}
        </div>
      )}

      <div className="mt-5 space-y-3">
        {next && (
          <Button className="min-h-[56px] break-words" onClick={() => navigate(`/visit/${next.id}`)}>
            {t('five.nextHouse', { name: motherTitle(next) })}
          </Button>
        )}
        <Button variant={next ? 'secondary' : 'primary'} className="min-h-[56px]" onClick={() => navigate('/today')}>
          {t('five.backToday')}
        </Button>
      </div>
    </main>
  );
}
