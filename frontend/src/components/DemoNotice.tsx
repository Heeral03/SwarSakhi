import { USE_MOCK } from '../lib/api';
import { t } from '../lib/i18n';

/** Shown in mock mode, so a canned result is never mistaken for a real one. */
export default function DemoNotice() {
  if (!USE_MOCK) return null;
  return (
    <p className="mb-2 rounded-card border border-attention bg-attention-bg px-3 py-1 text-small text-attention-text">
      {t('demo.notice')}
    </p>
  );
}
