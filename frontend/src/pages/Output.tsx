import PageHeader from '../components/PageHeader';
import { t } from '../lib/i18n';

export default function Output() {
  return (
    <main>
      <PageHeader title={t('output.title')} />
      <p className="text-muted">{t('output.placeholder')}</p>
    </main>
  );
}
