import { CircleCheck } from 'lucide-react';
import { useCallback, useEffect } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import BackPill from '../components/BackPill';
import Button from '../components/Button';
import Collapsible from '../components/Collapsible';
import CopyBlock from '../components/CopyBlock';
import CopyButton from '../components/CopyButton';
import { api } from '../lib/api';
import { formatDate } from '../lib/format';
import { fieldLabel, getLang, t } from '../lib/i18n';
import { babyName } from '../lib/register';
import type { SavedField } from '../lib/types';
import { useLoad } from '../lib/useLoad';

const card = 'break-words rounded-card border border-border bg-surface p-3 shadow-card';

/** Was anything saved for this field? */
const recorded = (field: SavedField) =>
  field.source === 'skipped' || Boolean(field.value || field.number || field.polarity || field.added_signs?.length);

function Field({ field }: { field: SavedField }) {
  const changed = field.source === 'typed_edit' || field.source === 'dictated_fix';
  let main: string | null = field.value;
  if (field.source === 'skipped') main = t('field.notTaken');
  else if (field.yes_no && field.polarity) main = t(`yesno.${field.polarity}`);
  else if (field.kind === 'number') main = field.number ? `${field.number} ${field.unit}`.trim() : field.value;

  return (
    <li className="py-2">
      <p className="text-small text-muted">{fieldLabel(field)}</p>
      <p className="whitespace-pre-wrap font-bold">{main || t('saved.notWritten')}</p>
      {/* Her words, when the line above is the app's yes/no or the number alone. */}
      {(field.yes_no || field.kind === 'number') && field.value && field.value !== main && field.value !== field.number && (
        <p className="text-small">{t('field.youSaid')} “{field.value}”</p>
      )}
      {field.added_signs?.map((sign) => (
        <p key={sign}>
          {sign} <span className="text-small text-muted">({t('sign.addedByYou')})</span>
        </p>
      ))}
      {changed && <p className="text-small text-primary">{t('visit.youChanged')}</p>}
    </li>
  );
}

/** The copy text for the government app: all of it with one tap, or part by part. */
function CopyForReport({ visitId }: { visitId: number }) {
  const load = useCallback(() => api.output(visitId, getLang()), [visitId]);
  const { data, failed, reload } = useLoad(load);
  if (failed) {
    return (
      <div className="mt-3 space-y-3">
        <p role="alert">{t('output.loadError')}</p>
        <Button variant="secondary" onClick={reload}>{t('retry')}</Button>
      </div>
    );
  }
  if (!data) return <p className="mt-3 text-muted">{t('loading')}</p>;
  const everything = data.blocks.map((block) => `${block.title}\n${block.text}`).join('\n\n');
  return (
    <div className="mt-3 space-y-2">
      <CopyButton text={everything} label={t('output.copyAll')} />
      <p className="text-center text-small text-muted">{t('visit.copyHint')}</p>
      <Collapsible title={t('visit.copyParts')}>
        <div className="space-y-2">
          {data.blocks.map((block) => <CopyBlock key={block.title} title={block.title} text={block.text} />)}
        </div>
      </Collapsible>
    </div>
  );
}

/** One saved visit: copy it, and see exactly what was kept. */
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
      <BackPill onClick={() => navigate(from ?? (data ? `/baby/${data.household_id}` : '/records'))} />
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
          <CopyForReport visitId={visitId} />

          <h2 className="mt-5">{t('visit.recorded')}</h2>
          <ul aria-label={t('visit.recorded')} className={`mt-2 divide-y divide-border ${card}`}>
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
