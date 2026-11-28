import { BarChart3, CalendarDays, FolderOpen } from 'lucide-react';
import { Link } from 'react-router-dom';
import { t } from '../lib/i18n';

const TABS = [
  { id: 'today', to: '/', icon: CalendarDays, label: 'tabs.today' },
  { id: 'records', to: '/records', icon: FolderOpen, label: 'tabs.records' },
  { id: 'report', to: '/report', icon: BarChart3, label: 'tabs.report' },
] as const;

export type Tab = (typeof TABS)[number]['id'];

/**
 * The tab a page belongs to. null on every other page: recording, review, saved and copy are
 * one task with one way out, and so is adding a baby.
 */
export function tabFor(pathname: string): Tab | null {
  if (/^\/(baby|mother)\/\d+\/?$/.test(pathname)) return 'records';
  return TABS.find((tab) => tab.to === pathname)?.id ?? null;
}

/** Each tab always shows its word. The current one is bold with a bar on top, not only blue. */
export default function TabBar({ active }: { active: Tab }) {
  return (
    <nav aria-label={t('tabs.label')} className="fixed inset-x-0 bottom-0 z-20 rounded-t-3xl bg-surface shadow-bar">
      <div className="mx-auto grid max-w-content grid-cols-3 gap-2 px-2">
        {TABS.map(({ id, to, icon: Icon, label }) => (
          <Link
            key={id}
            to={to}
            aria-current={id === active ? 'page' : undefined}
            className={`flex min-h-[56px] flex-col items-center justify-center border-t-4 py-1 text-small hover:no-underline ${
              id === active ? 'border-primary font-bold text-primary' : 'border-transparent text-muted'
            }`}
          >
            <span className={`rounded-full px-4 py-0.5 ${id === active ? 'bg-soft' : ''}`}>
              <Icon aria-hidden="true" size={22} />
            </span>
            {t(label)}
          </Link>
        ))}
      </div>
    </nav>
  );
}
