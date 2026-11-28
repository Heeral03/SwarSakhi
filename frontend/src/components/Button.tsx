import type { ButtonHTMLAttributes, ReactNode } from 'react';

type Variant = 'primary' | 'secondary';

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  children: ReactNode;
}

const base =
  'flex min-h-tap w-full items-center justify-center gap-2 rounded-card px-4 py-3 text-base font-semibold transition-colors duration-150 disabled:cursor-not-allowed disabled:border disabled:border-border disabled:bg-surface disabled:text-muted';

const variants: Record<Variant, string> = {
  primary: 'bg-primary text-white hover:bg-primary-hover',
  secondary: 'border border-border bg-surface text-ink hover:border-primary',
};

/** Full-width, text-labelled button. Every button needs a text label; no icon-only buttons. */
export default function Button({ variant = 'primary', className = '', children, ...rest }: ButtonProps) {
  return (
    <button type="button" className={`${base} ${variants[variant]} ${className}`} {...rest}>
      {children}
    </button>
  );
}
