import { useParams } from 'react-router-dom';
import PageHeader from '../components/PageHeader';
import { t } from '../lib/i18n';

export default function Output() {
  const { visitId } = useParams();
  return (
    <main>
      <PageHeader title={t('copy')} />
      <p className="text-muted">Visit {visitId}. Output screen placeholder.</p>
    </main>
  );
}
