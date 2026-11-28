import type { ButtonHTMLAttributes, ReactNode } from 'react';

type Variant = 'primary' | 'secondary';

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  children: ReactNode;
}

const base =
  'flex min-h-tap w-full items-center justify-center gap-2 rounded-card px-4 py-3 text-base font-semibold transition-colors duration-150 disabled:cursor-not-allowed disabled:border disabled:border-border disabled:bg-soft/50 disabled:text-muted disabled:shadow-none';

const variants: Record<Variant, string> = {
  primary: 'bg-primary text-white shadow-card hover:bg-primary-hover',
  secondary: 'border border-primary/25 bg-surface text-primary hover:border-primary',
};

/** Full-width, text-labelled button. Every button needs a text label; no icon-only buttons. */
export default function Button({ variant = 'primary', className = '', children, ...rest }: ButtonProps) {
  return (
    <button type="button" className={`${base} ${variants[variant]} ${className}`} {...rest}>
      {children}
    </button>
  );
}
