import PageHeader from '../components/PageHeader';
import { t } from '../lib/i18n';

export default function Records() {
  return (
    <main>
      <PageHeader title={t('records.title')} />
    </main>
  );
}
