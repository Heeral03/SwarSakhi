import { Baby, HeartHandshake } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import MenuRow from '../components/MenuRow';
import PageHeader from '../components/PageHeader';
import { t } from '../lib/i18n';

/** The only place to add someone. A mother already on the list is asked about on the next page. */
export default function AddNew() {
  const navigate = useNavigate();
  const go = (path: string) => navigate(path, { state: { backTo: '/add' } });
  return (
    <main className="lg:max-w-[880px]">
      <PageHeader title={t('menu.add')} backTo="/" />
      <div className="space-y-3 lg:grid lg:grid-cols-2 lg:gap-4 lg:space-y-0">
        <MenuRow icon={HeartHandshake} title={t('add.pregnant')} hint={t('add.pregnantHint')} onClick={() => go('/mother/new')} />
        <MenuRow icon={Baby} title={t('add.baby')} hint={t('add.babyHint')} onClick={() => go('/register')} />
      </div>
    </main>
  );
}
