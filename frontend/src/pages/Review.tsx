import { useParams } from 'react-router-dom';
import PageHeader from '../components/PageHeader';
import { t } from '../lib/i18n';

export default function Review() {
  const { visitId } = useParams();
  return (
    <main>
      <PageHeader title={t('app.name')} />
      <p className="text-muted">Visit {visitId}. Review screen placeholder.</p>
    </main>
  );
}
