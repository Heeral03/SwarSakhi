import { useState } from 'react';
import Button from './Button';
import { t } from '../lib/i18n';

interface CopyBlockProps {
  label: string;
  text: string;
}

/** A labelled block of text the ASHA copies into the government app. */
export default function CopyBlock({ label, text }: CopyBlockProps) {
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    await navigator.clipboard.writeText(text);
    setCopied(true);
  }

  return (
    <section className="rounded-card border border-border bg-surface p-4">
      <h2 className="text-base font-semibold">{label}</h2>
      <pre className="mt-2 whitespace-pre-wrap font-sans text-ink">{text}</pre>
      <div className="mt-3">
        <Button variant="secondary" onClick={handleCopy}>
          {copied ? t('copied') : t('copy')}
        </Button>
      </div>
    </section>
  );
}
