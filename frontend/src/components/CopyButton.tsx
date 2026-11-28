import { Copy } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { copyText } from '../lib/clipboard';
import { t } from '../lib/i18n';
import Button from './Button';

const SHOWN_MS = 2000;

/** A copy button that says "Copy ho gaya" for two seconds, only when the copy worked. */
interface CopyButtonProps {
  text: string;
  label: string;
  name?: string;
  variant?: 'primary' | 'secondary';
  /** As wide as its words, to sit beside a title. */
  compact?: boolean;
}

export default function CopyButton({ text, label, name, variant = 'primary', compact }: CopyButtonProps) {
  const [result, setResult] = useState<'done' | 'failed' | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  useEffect(() => () => clearTimeout(timer.current), []);

  async function copy() {
    clearTimeout(timer.current);
    const copied = await copyText(text);
    setResult(copied ? 'done' : 'failed');
    // A failure stays on screen: she must not think the text was copied.
    if (copied) timer.current = setTimeout(() => setResult(null), SHOWN_MS);
  }

  return (
    <div className={compact ? 'ml-auto max-w-full' : undefined}>
      <Button variant={variant} className={compact ? '!w-auto' : ''} aria-label={name} onClick={copy}>
        <Copy aria-hidden="true" size={20} />
        {label}
      </Button>
      <p role="status" className={result === 'failed' ? 'mt-1 text-small text-attention-text' : result ? 'mt-1 text-center font-semibold text-primary' : ''}>
        {result === 'done' && t('output.copied')}
        {result === 'failed' && t('output.copyFailed')}
      </p>
    </div>
  );
}
