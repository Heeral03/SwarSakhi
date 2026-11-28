import PageHeader from '../components/PageHeader';
import { t } from '../lib/i18n';

export default function Report() {
  return (
    <main>
      <PageHeader title={t('report.title')} />
    </main>
  );
}
