import { Home as HomeIcon } from 'lucide-react';
import { useCallback, useEffect } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import Button from '../components/Button';
import CopyBlock from '../components/CopyBlock';
import CopyButton from '../components/CopyButton';
import DemoNotice from '../components/DemoNotice';
import FollowUpList from '../components/FollowUpList';
import PageHeader from '../components/PageHeader';
import { api } from '../lib/api';
import { getLang, t } from '../lib/i18n';
import { babyName } from '../lib/register';
import { useLoad } from '../lib/useLoad';

export default function Output() {
  const visitId = Number(useParams().visitId);
  const navigate = useNavigate();
  // Opened from a baby's profile, "back" returns there; after saving, to the saved page.
  const from = (useLocation().state as { backTo?: string } | null)?.backTo;
  const load = useCallback(() => api.output(visitId, getLang()), [visitId]);
  const { data, failed, reload } = useLoad(load);
  useEffect(() => window.scrollTo(0, 0), []);

  const everything = data?.blocks.map((block) => `${block.title}\n${block.text}`).join('\n\n') ?? '';

  return (
    <main>
      <PageHeader
        title={data ? babyName(data) : t('output.title')}
        subtitle={data && t('home.visitDay', { day: data.visit_day })}
        backTo={from ?? `/saved/${visitId}`}
      />
      <DemoNotice />
      {!data && !failed && <p className="text-muted">{t('loading')}</p>}
      {failed && (
        <div className="space-y-3">
          <p role="alert">{t('output.loadError')}</p>
          <Button onClick={reload}>{t('retry')}</Button>
        </div>
      )}
      {data && (
        <>
          <div className="space-y-2">
            {data.blocks.map((block) => (
              <CopyBlock key={block.title} title={block.title} text={block.text} />
            ))}
          </div>
          <FollowUpList items={data.follow_ups} />
          <div className="mt-4">
            <CopyButton text={everything} label={t('output.copyAll')} />
          </div>
        </>
      )}
      <Button variant="secondary" className="mt-3" onClick={() => navigate('/')}>
        <HomeIcon aria-hidden="true" size={18} />
        {t('saved.home')}
      </Button>
    </main>
  );
}
