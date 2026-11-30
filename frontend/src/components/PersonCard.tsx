import { ChevronRight } from 'lucide-react';
import type { ReactNode } from 'react';
import Avatar from './Avatar';

interface PersonCardProps {
  /** The mother's name: it is how the ASHA knows the house. */
  name: string;
  /** Lines under the name. Spans only: this sits inside a button. */
  children: ReactNode;
  chip?: ReactNode;
  urgent?: boolean;
  onClick: () => void;
}

/** One mother or baby in a list. The whole card is the one tap target. */
export default function PersonCard({ name, children, chip, urgent = false, onClick }: PersonCardProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`flex w-full items-start gap-3 rounded-card border bg-surface p-3 text-left shadow-card transition-colors hover:border-primary lg:h-full ${
        urgent ? 'border-l-4 border-attention/60 border-l-attention' : 'border-border'
      }`}
    >
      <Avatar name={name} />
      <span className="min-w-0 flex-1">
        <span className="block break-words font-bold">{name}</span>
        {children}
        {chip && <span className="mt-1 flex flex-wrap gap-2">{chip}</span>}
      </span>
      <ChevronRight aria-hidden="true" size={22} className="mt-3 shrink-0 text-primary/60" />
    </button>
  );
}
