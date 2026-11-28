import type { LucideIcon } from 'lucide-react';

interface CategoryCardProps {
  icon: LucideIcon;
  title: string;
  hint: string;
  /** null while loading or if it could not be counted: never a made-up zero. */
  count: number | null;
  /** Set when the cards switch a list: which one is showing. */
  picked?: boolean;
  onClick: () => void;
}

/** One of the two big record books: mothers or babies. */
export default function CategoryCard({ icon: Icon, title, hint, count, picked, onClick }: CategoryCardProps) {
  const dark = picked === true;
  return (
    <button
      type="button"
      aria-pressed={picked}
      onClick={onClick}
      className={`flex min-w-0 flex-col items-start rounded-card border-2 p-3 text-left shadow-card transition-colors ${
        dark ? 'border-primary bg-primary text-white' : 'border-transparent bg-soft text-primary hover:border-primary'
      }`}
    >
      <span className={`flex h-10 w-10 items-center justify-center rounded-2xl ${dark ? 'bg-white/15' : 'bg-surface'}`}>
        <Icon aria-hidden="true" size={22} />
      </span>
      <span className="mt-2 break-words font-bold">{title}</span>
      <span data-testid="category-count" className="text-[32px] font-bold leading-normal">{count ?? '–'}</span>
      <span className={`break-words text-small ${dark ? 'text-soft' : 'text-muted'}`}>{hint}</span>
    </button>
  );
}
