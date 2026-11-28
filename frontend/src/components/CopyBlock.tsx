import { t } from '../lib/i18n';
import CopyButton from './CopyButton';

interface CopyBlockProps {
  title: string;
  text: string;
}

/** A titled block of text the ASHA copies into the government app. */
export default function CopyBlock({ title, text }: CopyBlockProps) {
  return (
    <section aria-label={title} className="rounded-card border border-border bg-surface p-3">
      {/* Title and button share a row. Outlined: "copy all" is this screen's one solid action. */}
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h2 className="pt-2 text-base font-semibold">{title}</h2>
        <CopyButton compact variant="secondary" text={text} label={t('copy')} name={`${t('copy')}: ${title}`} />
      </div>
      {/* Selectable, so it can be copied by hand if the button fails. */}
      <pre className="mt-2 select-text whitespace-pre-wrap break-words font-sans text-small text-ink">{text}</pre>
    </section>
  );
}
