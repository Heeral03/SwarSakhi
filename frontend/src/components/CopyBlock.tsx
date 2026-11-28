import { t } from '../lib/i18n';
import CopyButton from './CopyButton';

interface CopyBlockProps {
  title: string;
  text: string;
}

/** A titled block of text the ASHA copies into the government app. */
export default function CopyBlock({ title, text }: CopyBlockProps) {
  return (
    <section aria-label={title} className="rounded-card border border-border bg-surface p-4">
      <h2 className="text-base font-semibold">{title}</h2>
      {/* Selectable, so it can be copied by hand if the button fails. */}
      <pre className="mb-3 mt-2 select-text whitespace-pre-wrap break-words font-sans text-ink">{text}</pre>
      <CopyButton text={text} label={t('copy')} name={`${t('copy')}: ${title}`} />
    </section>
  );
}
