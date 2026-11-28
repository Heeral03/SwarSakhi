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
      className={`flex min-w-0 flex-col items-start rounded-card border-2 px-3 py-2 text-left shadow-card transition-colors ${
        dark ? 'border-primary bg-primary text-white' : 'border-transparent bg-soft text-primary hover:border-primary'
      }`}
    >
      <span className="flex w-full items-center justify-between gap-2">
        <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl max-[359px]:hidden ${dark ? 'bg-white/15' : 'bg-surface'}`}>
          <Icon aria-hidden="true" size={22} />
        </span>
      </span>
      <span className="flex w-full flex-wrap items-baseline justify-between gap-x-2">
        <span className="break-words font-bold">{title}</span>
        <span data-testid="category-count" className="text-[28px] font-bold leading-normal">{count ?? '–'}</span>
      </span>
      <span className={`break-words text-[15px] leading-normal ${dark ? 'text-soft' : 'text-muted'}`}>{hint}</span>
    </button>
  );
}
