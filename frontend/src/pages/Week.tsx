import PageHeader from '../components/PageHeader';
import { t } from '../lib/i18n';

export default function Week() {
  return (
    <main>
      <PageHeader title={t('next_visit')} />
      <p className="text-muted">This week's visits. Placeholder.</p>
    </main>
  );
}
