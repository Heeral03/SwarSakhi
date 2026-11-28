import { ChevronDown } from 'lucide-react';
import { useState, type ReactNode } from 'react';

interface CollapsibleProps {
  title: ReactNode;
  children: ReactNode;
  /** Keeps it open, for example while something inside still needs an answer. */
  forceOpen?: boolean;
  className?: string;
}

/** A native <details>, closed by default, with a tall tap target. No modal. */
export default function Collapsible({ title, children, forceOpen = false, className = '' }: CollapsibleProps) {
  const [userOpen, setUserOpen] = useState(false);
  return (
    <details
      className={`group rounded-card border border-border bg-surface/60 ${className}`}
      open={forceOpen || userOpen}
      onToggle={(event) => {
        // A native tap can close it even when it must stay open.
        if (forceOpen && !event.currentTarget.open) event.currentTarget.open = true;
        else setUserOpen(event.currentTarget.open);
      }}
    >
      <summary className="flex min-h-[56px] cursor-pointer list-none items-center justify-between gap-2 px-4 py-2 font-semibold [&::-webkit-details-marker]:hidden">
        <span>{title}</span>
        <ChevronDown aria-hidden="true" size={22} className="shrink-0 group-open:rotate-180" />
      </summary>
      <div className="px-2 pb-2">{children}</div>
    </details>
  );
}
