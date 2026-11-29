import { FileDown } from 'lucide-react';
import { useState } from 'react';
import { api } from '../lib/api';
import { saveFile } from '../lib/download';
import { getLang, t } from '../lib/i18n';
import Button from './Button';

/** Downloads this baby's home visit form, in the language on screen. */
export default function PdfButton({ householdId, variant = 'secondary' }: { householdId: number; variant?: 'primary' | 'secondary' }) {
  const [state, setState] = useState<'ready' | 'making' | 'failed'>('ready');

  async function download() {
    setState('making');
    try {
      const { blob, name } = await api.formPdf(householdId, getLang());
      saveFile(blob, name);
      setState('ready');
    } catch {
      setState('failed');
    }
  }

  return (
    <div>
      <Button variant={variant} className="min-h-[56px]" disabled={state === 'making'} onClick={download}>
        <FileDown aria-hidden="true" size={20} />
        {t(state === 'making' ? 'pdf.making' : 'pdf.download')}
      </Button>
      {state === 'failed' && <p role="alert" className="mt-1 text-small text-attention-text">{t('pdf.failed')}</p>}
    </div>
  );
}
