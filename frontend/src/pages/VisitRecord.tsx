import { CircleCheck, Copy } from 'lucide-react';
import { useCallback, useEffect } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import BackPill from '../components/BackPill';
import Button from '../components/Button';
import Collapsible from '../components/Collapsible';
import { api } from '../lib/api';
import { formatDate } from '../lib/format';
import { fieldLabel, t } from '../lib/i18n';
import { babyName } from '../lib/register';
import type { SavedField } from '../lib/types';
import { useLoad } from '../lib/useLoad';

const card = 'break-words rounded-card border border-border bg-surface p-3 shadow-card';

/** Was anything saved for this field? */
const recorded = (field: SavedField) =>
  field.source === 'skipped' || Boolean(field.value || field.number || field.polarity || field.added_signs?.length);

function Field({ field }: { field: SavedField }) {
  const changed = field.source === 'typed_edit' || field.source === 'dictated_fix';
  const label = fieldLabel(field);
  let main: string | null = field.value;
  if (field.source === 'skipped') main = t('field.notTaken');
  else if (field.yes_no && field.polarity) main = t(`yesno.${field.polarity}`);
  else if (field.kind === 'number') main = field.number ? `${field.number} ${field.unit}`.trim() : field.value;

  return (
    <li className={card}>
      <p className="text-small text-muted">{label}</p>
      <p className="whitespace-pre-wrap font-bold">{main || t('saved.notWritten')}</p>
      {/* Her words, when the line above is the app's yes/no or the number alone. */}
      {(field.yes_no || field.kind === 'number') && field.value && field.value !== main && (
        <p className="mt-1 text-small">{t('field.youSaid')} “{field.value}”</p>
      )}
      {field.added_signs?.map((sign) => (
        <p key={sign} className="mt-1">
          {sign} <span className="text-small text-muted">({t('sign.addedByYou')})</span>
        </p>
      ))}
      {changed && <p className="mt-1 text-small text-primary">{t('visit.youChanged')}</p>}
    </li>
  );
}

/** One saved visit, exactly as it was kept: every answer, then her whole recap. */
export default function VisitRecord() {
  const visitId = Number(useParams().visitId);
  const navigate = useNavigate();
  const from = (useLocation().state as { backTo?: string } | null)?.backTo;
  const load = useCallback(() => api.visit(visitId), [visitId]);
  const { data, failed, reload } = useLoad(load);
  useEffect(() => window.scrollTo(0, 0), []);

  const said = data?.fields.filter(recorded) ?? [];
  const unsaid = data?.fields.filter((field) => !recorded(field)) ?? [];
  // The server's UTC time without a zone: shown as the phone's date.
  const savedOn = data?.saved_at ? new Date(/[zZ]|[+-]\d\d:\d\d$/.test(data.saved_at) ? data.saved_at : `${data.saved_at}Z`) : null;
  const day = savedOn && [savedOn.getFullYear(), savedOn.getMonth() + 1, savedOn.getDate()].map((n) => String(n).padStart(2, '0')).join('-');

  return (
    <main>
      <BackPill onClick={() => navigate(from ?? (data ? `/baby/${data.household_id}?tab=visits` : '/records'))} />
      {!data && !failed && <p className="text-muted">{t('loading')}</p>}
      {failed && (
        <div className="space-y-3">
          <p role="alert">{t('visit.loadError')}</p>
          <Button variant="secondary" onClick={reload}>{t('retry')}</Button>
        </div>
      )}
      {data && (
        <>
          <h1 className="break-words">{babyName(data)}</h1>
          {day && (
            <p className="mt-1 flex items-center gap-2 font-semibold text-primary">
              <CircleCheck aria-hidden="true" size={20} className="shrink-0" />
              {t('visit.savedOn', { day: data.visit_day, date: formatDate(day) })}
            </p>
          )}
          <Button className="mt-3" onClick={() => navigate(`/visit/${visitId}/output`, { state: { backTo: `/record/visit/${visitId}` } })}>
            <Copy aria-hidden="true" size={20} />
            {t('visit.openCopy')}
          </Button>

          <h2 className="mt-5">{t('visit.recorded')}</h2>
          <ul aria-label={t('visit.recorded')} className="mt-2 space-y-2">
            {said.map((field) => <Field key={field.id} field={field} />)}
          </ul>
          {unsaid.length > 0 && (
            <div className="mt-2">
              <Collapsible title={t('visit.unsaid', { count: unsaid.length })}>
                <ul className="space-y-1 px-2 text-small text-muted">
                  {unsaid.map((field) => <li key={field.id}>{fieldLabel(field)}</li>)}
                </ul>
              </Collapsible>
            </div>
          )}

          <h2 className="mt-5">{t('visit.fullRecap')}</h2>
          <p data-testid="full-recap" className={`mt-2 whitespace-pre-wrap ${card}`}>{data.recap_text}</p>
        </>
      )}
    </main>
  );
}
