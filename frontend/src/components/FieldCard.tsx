import type { ReactNode } from 'react';
import StatusPill, { type FieldStatus } from './StatusPill';

interface FieldCardProps {
  label: string;
  value?: string | null;
  status: FieldStatus;
  children?: ReactNode;
}

/** One form field: label, value, status, and a slot for the voice fix box under a flag. */
export default function FieldCard({ label, value, status, children }: FieldCardProps) {
  return (
    <section className="rounded-card border border-border bg-surface p-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-base font-semibold">{label}</h2>
        <StatusPill status={status} />
      </div>
      <p className="mt-2 text-ink">{value ?? '—'}</p>
      {children && <div className="mt-3">{children}</div>}
    </section>
  );
}
