import { BarChart3, CalendarCheck, FolderOpen, UserPlus } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import MenuRow from '../components/MenuRow';
import { api } from '../lib/api';
import { t } from '../lib/i18n';
import { useLoad } from '../lib/useLoad';

/** The one home page: four things she can do, and nothing else. */
export default function Home() {
  const navigate = useNavigate();
  const { data } = useLoad(api.households);
  const due = data?.filter((visit) => visit.due_state !== 'later').length ?? null;

  return (
    <main className="lg:max-w-[880px]">
      <div className="flex items-center gap-3 rounded-card bg-[#FEFAEF] px-3 py-1 shadow-card">
        <img src="/logo-mark.png" alt="" className="h-12 w-12 shrink-0" />
        <div className="min-w-0">
          <h1 className="!text-[22px] !leading-normal">{t('login.title')}</h1>
          <p className="text-[13px] italic leading-normal text-primary">{t('brand.tagline')}</p>
        </div>
      </div>
      <nav aria-label={t('home.menu')} className="mt-3 space-y-3 max-[359px]:space-y-2 lg:mt-5 lg:grid lg:grid-cols-2 lg:gap-4 lg:space-y-0">
        <MenuRow main icon={CalendarCheck} title={t('menu.today')} hint={t('menu.todayHint')} count={due} onClick={() => navigate('/today')} />
        <MenuRow icon={FolderOpen} title={t('menu.records')} hint={t('menu.recordsHint')} onClick={() => navigate('/records')} />
        <MenuRow icon={BarChart3} title={t('menu.report')} hint={t('menu.reportHint')} onClick={() => navigate('/report')} />
        <MenuRow icon={UserPlus} title={t('menu.add')} hint={t('menu.addHint')} onClick={() => navigate('/add')} />
      </nav>
    </main>
  );
}
