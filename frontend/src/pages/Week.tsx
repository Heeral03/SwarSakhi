import PageHeader from '../components/PageHeader';
import { t } from '../lib/i18n';

export default function Week() {
  return (
    <main>
      <PageHeader title={t('week.title')} />
      <p className="text-muted">{t('week.placeholder')}</p>
    </main>
  );
}
