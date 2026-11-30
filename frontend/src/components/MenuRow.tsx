import { ChevronRight, type LucideIcon } from 'lucide-react';

interface MenuRowProps {
  icon: LucideIcon;
  title: string;
  hint: string;
  /** A count on the right. null while loading or unknown: never a made-up zero. */
  count?: number | null;
  /** The main thing to do. One per screen. */
  main?: boolean;
  onClick: () => void;
}

/** One big, plain choice: a picture, a name, one line saying what is inside. */
export default function MenuRow({ icon: Icon, title, hint, count, main = false, onClick }: MenuRowProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`flex min-h-[84px] w-full items-center gap-3 rounded-card border-2 px-3 py-2 max-[359px]:min-h-[68px] max-[359px]:gap-2 max-[359px]:py-1 text-left shadow-card transition-colors lg:min-h-[128px] lg:px-5 ${
        main ? 'border-primary bg-primary text-white' : 'border-transparent bg-surface text-primary hover:border-primary'
      }`}
    >
      <span className={`flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl max-[359px]:h-11 max-[359px]:w-11 ${main ? 'bg-white/15' : 'bg-soft'}`}>
        <Icon aria-hidden="true" size={30} />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block break-words text-[22px] font-bold leading-normal max-[359px]:text-[19px]">{title}</span>
        <span className={`block break-words text-[15px] leading-normal max-[359px]:hidden ${main ? 'text-soft' : 'text-muted'}`}>{hint}</span>
      </span>
      {count !== undefined && (
        <span data-testid="menu-count" className="shrink-0 text-[30px] font-bold leading-normal">{count ?? '–'}</span>
      )}
      <ChevronRight aria-hidden="true" size={24} className="shrink-0 opacity-60 max-[359px]:hidden" />
    </button>
  );
}
