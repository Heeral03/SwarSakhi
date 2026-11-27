import { useEffect, useState } from 'react';
import PageHeader from '../components/PageHeader';
import { api } from '../lib/api';
import { t } from '../lib/i18n';

type Status = 'checking' | 'connected' | 'offline';

export default function Home() {
  const [status, setStatus] = useState<Status>('checking');

  useEffect(() => {
    api
      .health()
      .then(() => setStatus('connected'))
      .catch(() => setStatus('offline'));
  }, []);

  return (
    <main>
      <PageHeader title={t('today_visits')} />
      <p className="text-muted">
        {status === 'checking' && '…'}
        {status === 'connected' && 'Connected'}
        {status === 'offline' && 'API not reachable. Start the backend with make backend.'}
      </p>
    </main>
  );
}
