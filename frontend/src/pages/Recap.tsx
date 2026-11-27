import { useParams } from 'react-router-dom';
import PageHeader from '../components/PageHeader';
import { t } from '../lib/i18n';

export default function Recap() {
  const { householdId } = useParams();
  return (
    <main>
      <PageHeader title={t('speak_recap')} />
      <p className="text-muted">Household {householdId}. Recap screen placeholder.</p>
    </main>
  );
}
