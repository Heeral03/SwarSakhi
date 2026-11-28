import { ArrowLeft } from 'lucide-react';
import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { t } from '../lib/i18n';

interface PageHeaderProps {
  title: string;
  subtitle?: ReactNode;
  backTo?: string;
}

/** Screen title with an optional back link and one-line subtitle. */
export default function PageHeader({ title, subtitle, backTo }: PageHeaderProps) {
  return (
    <header className="mb-3">
      {backTo && (
        <Link
          to={backTo}
          className="mb-2 inline-flex min-h-tap items-center gap-2 rounded-full border border-border bg-surface pl-3 pr-4 font-semibold hover:no-underline"
        >
          <ArrowLeft aria-hidden="true" size={20} />
          {t('back')}
        </Link>
      )}
      <h1 className="break-words">{title}</h1>
      {subtitle && <p className="mt-1 text-muted">{subtitle}</p>}
    </header>
  );
}
